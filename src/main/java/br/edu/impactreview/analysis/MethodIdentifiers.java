package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.ImportDeclaration;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.EnumConstantDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.Parameter;
import com.github.javaparser.ast.body.TypeDeclaration;
import com.github.javaparser.ast.expr.ObjectCreationExpr;
import com.github.javaparser.ast.nodeTypes.NodeWithTypeParameters;
import com.github.javaparser.ast.type.ClassOrInterfaceType;
import com.github.javaparser.ast.type.Type;
import com.github.javaparser.ast.type.TypeParameter;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;
import com.github.javaparser.resolution.declarations.ResolvedParameterDeclaration;
import com.github.javaparser.resolution.declarations.ResolvedTypeParameterDeclaration;
import com.github.javaparser.resolution.types.ResolvedType;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

final class MethodIdentifiers {
    private MethodIdentifiers() {
    }

    static MethodId from(CallableDeclaration<?> declaration) {
        return new MethodId(
                enclosingTypeName(declaration),
                declaration.getNameAsString(),
                parameterTypes(declaration));
    }

    static MethodId fromResolved(ResolvedMethodDeclaration resolved) {
        List<String> params = new ArrayList<>(resolved.getNumberOfParams());
        for (int index = 0; index < resolved.getNumberOfParams(); index++) {
            ResolvedParameterDeclaration param = resolved.getParam(index);
            ResolvedType type = param.getType();
            String canonical = canonicalResolvedType(type, new HashSet<>());
            if (param.isVariadic() && !type.isArray()) {
                canonical = canonical + "[]";
            }
            params.add(canonical);
        }
        return new MethodId(
                normalize(resolved.declaringType().getQualifiedName()),
                resolved.getName(),
                params);
    }

    static String signature(CallableDeclaration<?> declaration) {
        if (declaration instanceof MethodDeclaration method) {
            return method.getDeclarationAsString(true, true, true);
        }
        if (declaration instanceof ConstructorDeclaration constructor) {
            return constructor.getDeclarationAsString(true, true, true);
        }
        return declaration.getNameAsString();
    }

    static String normalize(String qualifiedName) {
        String replaced = qualifiedName.replace('$', '.');
        StringBuilder builder = new StringBuilder();
        int depth = 0;
        for (int index = 0; index < replaced.length(); index++) {
            char current = replaced.charAt(index);
            if (current == '<') {
                depth++;
            } else if (current == '>') {
                if (depth > 0) {
                    depth--;
                }
            } else if (depth == 0 && !Character.isWhitespace(current)) {
                builder.append(current);
            }
        }
        return builder.toString();
    }

    static String simpleTypeName(String canonicalType) {
        int arrayStart = canonicalType.indexOf('[');
        String base = arrayStart >= 0 ? canonicalType.substring(0, arrayStart) : canonicalType;
        String suffix = arrayStart >= 0 ? canonicalType.substring(arrayStart) : "";
        int dot = base.lastIndexOf('.');
        String simple = dot >= 0 ? base.substring(dot + 1) : base;
        return simple + suffix;
    }

    private static List<String> parameterTypes(CallableDeclaration<?> declaration) {
        List<String> params = new ArrayList<>(declaration.getParameters().size());
        for (Parameter parameter : declaration.getParameters()) {
            params.add(canonicalParameterType(parameter, declaration));
        }
        return params;
    }

    private static String canonicalParameterType(Parameter parameter, CallableDeclaration<?> declaration) {
        String canonical;
        try {
            ResolvedType resolvedType = parameter.getType().resolve();
            canonical = canonicalResolvedType(resolvedType, new HashSet<>());
        } catch (RuntimeException ignored) {
            canonical = canonicalAstType(parameter.getType(), declaration, new HashSet<>());
        }
        return parameter.isVarArgs() ? canonical + "[]" : canonical;
    }

    private static String canonicalResolvedType(ResolvedType type, Set<String> visitedTypeVars) {
        if (type.isPrimitive()) {
            return type.asPrimitive().describe();
        }
        if (type.isArray()) {
            return canonicalResolvedType(type.asArrayType().getComponentType(), visitedTypeVars) + "[]";
        }
        if (type.isReferenceType()) {
            return normalize(type.asReferenceType().getQualifiedName());
        }
        if (type.isTypeVariable()) {
            ResolvedTypeParameterDeclaration typeParam = type.asTypeVariable().asTypeParameter();
            String key = typeParam.getQualifiedName();
            if (visitedTypeVars.add(key)) {
                try {
                    List<ResolvedTypeParameterDeclaration.Bound> bounds = typeParam.getBounds();
                    if (!bounds.isEmpty()) {
                        return canonicalResolvedType(bounds.get(0).getType(), visitedTypeVars);
                    }
                } catch (RuntimeException ignored) {
                    // Fall back to java.lang.Object when bound cannot be resolved.
                }
            }
            return "java.lang.Object";
        }
        if (type.isWildcard()) {
            if (type.asWildcard().isBounded()) {
                return canonicalResolvedType(type.asWildcard().getBoundedType(), visitedTypeVars);
            }
            return "java.lang.Object";
        }
        return normalize(type.describe());
    }

    private static String canonicalAstType(
            Type type,
            CallableDeclaration<?> declaration,
            Set<String> visitedTypeVars
    ) {
        if (type.isPrimitiveType()) {
            return type.asPrimitiveType().asString();
        }
        if (type.isArrayType()) {
            return canonicalAstType(type.asArrayType().getComponentType(), declaration, visitedTypeVars) + "[]";
        }
        if (type.isClassOrInterfaceType()) {
            String rawName = rawClassOrInterfaceName(type.asClassOrInterfaceType());
            int dot = rawName.indexOf('.');
            if (dot < 0) {
                Optional<TypeParameter> typeParam = findTypeParameter(declaration, rawName);
                if (typeParam.isPresent()) {
                    if (visitedTypeVars.add(rawName) && !typeParam.get().getTypeBound().isEmpty()) {
                        return canonicalAstType(typeParam.get().getTypeBound().get(0), declaration, visitedTypeVars);
                    }
                    return "java.lang.Object";
                }
                return qualifySimpleAstType(rawName, declaration);
            }
            String first = rawName.substring(0, dot);
            String rest = rawName.substring(dot);
            Optional<String> imported = findExplicitImport(declaration, first);
            if (imported.isPresent()) {
                return normalize(imported.get() + rest);
            }
            Optional<String> nested = findDeclaredType(declaration, first);
            if (nested.isPresent()) {
                return normalize(nested.get() + rest);
            }
            if (isJavaLangType(first)) {
                return "java.lang." + normalize(rawName);
            }
            return normalize(rawName);
        }
        return normalize(type.asString());
    }

    private static String rawClassOrInterfaceName(ClassOrInterfaceType type) {
        return type.getScope()
                .map(scope -> rawClassOrInterfaceName(scope) + "." + type.getNameAsString())
                .orElseGet(type::getNameAsString);
    }

    private static Optional<TypeParameter> findTypeParameter(CallableDeclaration<?> declaration, String name) {
        Node current = declaration;
        while (current != null) {
            if (current instanceof NodeWithTypeParameters<?> withTypeParams) {
                for (TypeParameter typeParameter : withTypeParams.getTypeParameters()) {
                    if (typeParameter.getNameAsString().equals(name)) {
                        return Optional.of(typeParameter);
                    }
                }
            }
            current = current.getParentNode().orElse(null);
        }
        return Optional.empty();
    }

    private static String qualifySimpleAstType(String simpleName, CallableDeclaration<?> declaration) {
        Optional<String> imported = findExplicitImport(declaration, simpleName);
        if (imported.isPresent()) {
            return normalize(imported.get());
        }
        Optional<String> declared = findDeclaredType(declaration, simpleName);
        if (declared.isPresent()) {
            return normalize(declared.get());
        }
        if (isJavaLangType(simpleName)) {
            return "java.lang." + simpleName;
        }
        Optional<CompilationUnit> unit = declaration.findCompilationUnit();
        if (unit.isPresent()) {
            boolean hasWildcardImport = unit.get().getImports().stream()
                    .anyMatch(imp -> !imp.isStatic() && imp.isAsterisk());
            if (!hasWildcardImport && unit.get().getPackageDeclaration().isPresent()) {
                String pkg = unit.get().getPackageDeclaration().get().getNameAsString();
                if (!pkg.isEmpty()) {
                    return pkg + "." + simpleName;
                }
            }
        }
        return normalize(simpleName);
    }

    private static Optional<String> findExplicitImport(Node node, String simpleName) {
        Optional<CompilationUnit> unit = node.findCompilationUnit();
        if (unit.isEmpty()) {
            return Optional.empty();
        }
        String suffix = "." + simpleName;
        for (ImportDeclaration imp : unit.get().getImports()) {
            if (imp.isStatic() || imp.isAsterisk()) {
                continue;
            }
            String importedName = imp.getNameAsString();
            if (importedName.equals(simpleName) || importedName.endsWith(suffix)) {
                return Optional.of(importedName);
            }
        }
        return Optional.empty();
    }

    private static Optional<String> findDeclaredType(Node node, String simpleName) {
        Node current = node.getParentNode().orElse(null);
        while (current != null) {
            if (current instanceof TypeDeclaration<?> enclosing) {
                if (enclosing.getNameAsString().equals(simpleName)) {
                    return Optional.of(qualifiedTypeName(enclosing));
                }
                for (var member : enclosing.getMembers()) {
                    if (member instanceof TypeDeclaration<?> nested
                            && nested.getNameAsString().equals(simpleName)) {
                        return Optional.of(qualifiedTypeName(nested));
                    }
                }
            }
            current = current.getParentNode().orElse(null);
        }
        Optional<CompilationUnit> unit = node.findCompilationUnit();
        if (unit.isPresent()) {
            for (TypeDeclaration<?> topLevel : unit.get().getTypes()) {
                if (topLevel.getNameAsString().equals(simpleName)) {
                    return Optional.of(qualifiedTypeName(topLevel));
                }
            }
        }
        return Optional.empty();
    }

    private static boolean isJavaLangType(String simpleName) {
        try {
            Class.forName("java.lang." + simpleName, false, Object.class.getClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError ignored) {
            return false;
        }
    }

    private static String qualifiedTypeName(TypeDeclaration<?> type) {
        List<String> names = new ArrayList<>();
        Node current = type;
        while (current != null) {
            if (current instanceof TypeDeclaration<?> decl) {
                names.add(decl.getNameAsString());
            } else if (current instanceof ObjectCreationExpr oce && oce.getAnonymousClassBody().isPresent()) {
                names.add("Anonymous" + anonymousOrdinal(oce));
            } else if (current instanceof EnumConstantDeclaration enumConst && !enumConst.getClassBody().isEmpty()) {
                names.add(enumConst.getNameAsString());
            }
            current = current.getParentNode().orElse(null);
        }
        Collections.reverse(names);
        String packageName = "";
        Optional<CompilationUnit> unit = type.findCompilationUnit();
        if (unit.isPresent() && unit.get().getPackageDeclaration().isPresent()) {
            packageName = unit.get().getPackageDeclaration().get().getNameAsString();
        }
        String typeName = String.join(".", names);
        return packageName.isEmpty() ? typeName : packageName + "." + typeName;
    }

    private static String enclosingTypeName(Node node) {
        List<String> names = new ArrayList<>();
        Node current = node.getParentNode().orElse(null);
        while (current != null) {
            if (current instanceof TypeDeclaration<?> type) {
                names.add(type.getNameAsString());
            } else if (current instanceof ObjectCreationExpr oce && oce.getAnonymousClassBody().isPresent()) {
                names.add("Anonymous" + anonymousOrdinal(oce));
            } else if (current instanceof EnumConstantDeclaration enumConst && !enumConst.getClassBody().isEmpty()) {
                names.add(enumConst.getNameAsString());
            }
            current = current.getParentNode().orElse(null);
        }
        Collections.reverse(names);
        String packageName = "";
        Optional<CompilationUnit> unit = node.findCompilationUnit();
        if (unit.isPresent() && unit.get().getPackageDeclaration().isPresent()) {
            packageName = unit.get().getPackageDeclaration().get().getNameAsString();
        }
        String typeName = String.join(".", names);
        if (typeName.isEmpty()) {
            return packageName.isEmpty() ? "unknown" : packageName;
        }
        return packageName.isEmpty() ? typeName : packageName + "." + typeName;
    }

    private static int anonymousOrdinal(ObjectCreationExpr target) {
        Node scope = target.getParentNode().orElse(null);
        while (scope != null && !(scope instanceof TypeDeclaration<?>) && !(scope instanceof CompilationUnit)) {
            scope = scope.getParentNode().orElse(null);
        }
        if (scope == null) {
            return 1;
        }
        int ordinal = 0;
        for (ObjectCreationExpr candidate : scope.findAll(ObjectCreationExpr.class)) {
            if (candidate.getAnonymousClassBody().isPresent()) {
                ordinal++;
                if (candidate == target) {
                    return ordinal;
                }
            }
        }
        return Math.max(ordinal, 1);
    }
}
