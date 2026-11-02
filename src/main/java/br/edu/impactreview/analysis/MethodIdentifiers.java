package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;

final class MethodIdentifiers {
    private MethodIdentifiers() {
    }

    static MethodId from(CallableDeclaration<?> declaration) {
        return new MethodId(
                enclosingTypeName(declaration),
                declaration.getNameAsString(),
                declaration.getParameters().size());
    }

    static MethodId fromResolved(ResolvedMethodDeclaration resolved) {
        return new MethodId(
                normalize(resolved.declaringType().getQualifiedName()),
                resolved.getName(),
                resolved.getNumberOfParams());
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
            } else if (depth == 0) {
                builder.append(current);
            }
        }
        return builder.toString();
    }

    private static String enclosingTypeName(Node node) {
        List<String> names = new ArrayList<>();
        Node current = node;
        while (current != null) {
            if (current instanceof TypeDeclaration<?> type) {
                names.add(type.getNameAsString());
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
}
