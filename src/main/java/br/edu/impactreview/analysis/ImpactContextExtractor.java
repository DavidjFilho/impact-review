package br.edu.impactreview.analysis;

import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class ImpactContextExtractor {
    public String extract(List<ChangedMethod> changedMethods, List<ImpactedMethod> impactedMethods, CallGraph graph) {
        StringBuilder builder = new StringBuilder();
        builder.append("STRUCTURAL IMPACT CONTEXT\n");
        if (changedMethods.isEmpty()) {
            builder.append("\nNo changed methods were mapped from the diff.\n");
            return builder.toString();
        }
        Set<MethodId> changedIds = new LinkedHashSet<>();
        Set<MethodId> impactedIds = new LinkedHashSet<>();
        for (ChangedMethod changedMethod : changedMethods) {
            changedIds.add(changedMethod.id());
        }
        for (ImpactedMethod impactedMethod : impactedMethods) {
            impactedIds.add(impactedMethod.id());
        }
        for (ChangedMethod changedMethod : changedMethods) {
            builder.append("\nChanged method:\n");
            builder.append(changedMethod.id().stableId()).append('\n');
            List<ImpactedMethod> related = impactedMethods.stream()
                    .filter(method -> changedMethod.id().equals(method.impactedBy()))
                    .toList();
            if (related.isEmpty()) {
                builder.append("\nNo impacted callers outside the diff were found for this method.\n");
                continue;
            }
            for (ImpactedMethod caller : related) {
                builder.append("\nImpacted caller outside the diff:\n\n");
                builder.append("File:\n").append(caller.filePath()).append("\n\n");
                builder.append("Method:\n").append(caller.id().stableId()).append("\n\n");
                builder.append("Relationship:\n");
                appendRelationships(builder, caller, graph, changedIds, impactedIds);
                builder.append("\nDepth:\n").append(caller.depth()).append("\n\n");
                builder.append("Source:\n").append(caller.sourceCode() == null ? "" : caller.sourceCode().strip()).append('\n');
            }
        }
        return builder.toString();
    }

    private void appendRelationships(
            StringBuilder builder,
            ImpactedMethod caller,
            CallGraph graph,
            Set<MethodId> changedIds,
            Set<MethodId> impactedIds
    ) {
        boolean found = false;
        for (MethodId callee : graph.calleesOf(caller.id())) {
            if (callee.equals(caller.impactedBy()) || changedIds.contains(callee) || impactedIds.contains(callee)) {
                builder.append(display(caller.id())).append('\n');
                builder.append("CALLS\n");
                builder.append(display(callee)).append('\n');
                found = true;
            }
        }
        if (!found) {
            builder.append(display(caller.id()))
                    .append(" is within the impact depth of ")
                    .append(display(caller.impactedBy()))
                    .append('\n');
        }
    }

    private String display(MethodId id) {
        String typeName = id.typeName();
        int dot = typeName.lastIndexOf('.');
        String simpleName = dot >= 0 ? typeName.substring(dot + 1) : typeName;
        return simpleName + "." + id.methodName() + "()";
    }
}
