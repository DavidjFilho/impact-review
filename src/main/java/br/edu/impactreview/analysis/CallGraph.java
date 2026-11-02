package br.edu.impactreview.analysis;

import br.edu.impactreview.model.CallEdge;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ResolutionKind;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CallGraph {
    private final Map<MethodId, Set<MethodId>> outgoing = new LinkedHashMap<>();
    private final Map<MethodId, Set<MethodId>> incoming = new LinkedHashMap<>();
    private final List<CallEdge> edges = new ArrayList<>();

    public void addCall(MethodId caller, MethodId callee, ResolutionKind resolution) {
        Set<MethodId> callees = outgoing.computeIfAbsent(caller, ignored -> new LinkedHashSet<>());
        if (!callees.add(callee)) {
            return;
        }
        incoming.computeIfAbsent(callee, ignored -> new LinkedHashSet<>()).add(caller);
        edges.add(new CallEdge(caller, callee, resolution));
    }

    public Set<MethodId> calleesOf(MethodId caller) {
        return Collections.unmodifiableSet(outgoing.getOrDefault(caller, Set.of()));
    }

    public Set<MethodId> callersOf(MethodId callee) {
        return Collections.unmodifiableSet(incoming.getOrDefault(callee, Set.of()));
    }

    public List<CallEdge> edges() {
        return List.copyOf(edges);
    }

    public int edgeCount() {
        return edges.size();
    }
}
