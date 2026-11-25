package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.MethodInfo;
import br.edu.impactreview.model.ResolutionKind;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.ArrayList;
import java.util.List;

public final class CallGraphBuilder {
    private static final Logger log = LoggerFactory.getLogger(CallGraphBuilder.class);

    public CallGraph build(ProjectModel model) {
        CallGraph graph = new CallGraph();
        MethodIndex index = model.methodIndex();
        for (var unit : model.compilationUnits()) {
            List<CallableDeclaration<?>> declarations = new ArrayList<>();
            declarations.addAll(unit.findAll(MethodDeclaration.class));
            declarations.addAll(unit.findAll(ConstructorDeclaration.class));
            for (CallableDeclaration<?> declaration : declarations) {
                if (declaration.getRange().isEmpty()) {
                    continue;
                }
                MethodId caller = MethodIdentifiers.from(declaration);
                for (MethodCallExpr call : declaration.findAll(MethodCallExpr.class)) {
                    if (!ownedBy(call, declaration)) {
                        continue;
                    }
                    link(graph, index, caller, call);
                }
            }
        }
        return graph;
    }

    private void link(CallGraph graph, MethodIndex index, MethodId caller, MethodCallExpr call) {
        try {
            ResolvedMethodDeclaration resolved = call.resolve();
            if (!linkResolved(graph, index, caller, resolved)) {
                log.debug(
                        "Resolved call {}({}) in {} is outside the project and was ignored",
                        call.getNameAsString(),
                        call.getArguments().size(),
                        caller);
            }
        } catch (RuntimeException exception) {
            log.warn(
                    "Could not resolve {}({}) in {}: {}",
                    call.getNameAsString(),
                    call.getArguments().size(),
                    caller,
                    exception.getMessage());
            linkHeuristic(graph, index, caller, call);
        }
    }

    private boolean linkResolved(
            CallGraph graph,
            MethodIndex index,
            MethodId caller,
            ResolvedMethodDeclaration resolved
    ) {
        MethodId resolvedId = MethodIdentifiers.fromResolved(resolved);
        if (index.get(resolvedId).isPresent()) {
            graph.addCall(caller, resolvedId, ResolutionKind.RESOLVED);
            return true;
        }
        List<MethodInfo> sameType = index.find(resolvedId.methodName(), resolvedId.parameterCount()).stream()
                .filter(info -> info.id().typeName().equals(resolvedId.typeName()))
                .toList();
        if (sameType.size() == 1) {
            graph.addCall(caller, sameType.get(0).id(), ResolutionKind.RESOLVED);
            return true;
        }
        if (sameType.size() > 1) {
            List<MethodInfo> simpleMatches = sameType.stream()
                    .filter(info -> sameSimpleParameterTypes(info.id(), resolvedId))
                    .toList();
            if (simpleMatches.size() == 1) {
                graph.addCall(caller, simpleMatches.get(0).id(), ResolutionKind.RESOLVED);
                return true;
            }
            log.warn(
                    "Resolved call {} in {} matched {} overloads in {} without an exact signature match",
                    resolvedId,
                    caller,
                    sameType.size(),
                    resolvedId.typeName());
        }
        return false;
    }

    private boolean sameSimpleParameterTypes(MethodId left, MethodId right) {
        List<String> leftParams = left.parameterTypes();
        List<String> rightParams = right.parameterTypes();
        if (leftParams.size() != rightParams.size()) {
            return false;
        }
        for (int index = 0; index < leftParams.size(); index++) {
            String leftSimple = MethodIdentifiers.simpleTypeName(leftParams.get(index));
            String rightSimple = MethodIdentifiers.simpleTypeName(rightParams.get(index));
            if (!leftSimple.equals(rightSimple)) {
                return false;
            }
        }
        return true;
    }

    private void linkHeuristic(CallGraph graph, MethodIndex index, MethodId caller, MethodCallExpr call) {
        String name = call.getNameAsString();
        int arity = call.getArguments().size();
        List<MethodInfo> matches = index.find(name, arity);
        if (matches.size() == 1) {
            graph.addCall(caller, matches.get(0).id(), ResolutionKind.HEURISTIC);
            log.warn("Heuristic resolution: {} calls {}", caller, matches.get(0).id().stableId());
            return;
        }
        if (matches.size() > 1) {
            log.warn("Ambiguous call {}({}) in {} matches {} methods", name, arity, caller, matches.size());
            return;
        }
        log.warn("Unresolved call {}({}) in {}", name, arity, caller);
    }

    private boolean ownedBy(MethodCallExpr call, CallableDeclaration<?> owner) {
        Node current = call.getParentNode().orElse(null);
        while (current != null) {
            if (current == owner) {
                return true;
            }
            if (current instanceof CallableDeclaration<?>) {
                return false;
            }
            current = current.getParentNode().orElse(null);
        }
        return false;
    }
}
