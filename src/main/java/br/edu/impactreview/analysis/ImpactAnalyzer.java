package br.edu.impactreview.analysis;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.MethodInfo;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

public final class ImpactAnalyzer {
    public static final int DEFAULT_LIMIT = 10;

    private static final Logger log = LoggerFactory.getLogger(ImpactAnalyzer.class);

    public List<ImpactedMethod> analyze(
            List<ChangedMethod> changedMethods,
            CallGraph graph,
            MethodIndex index,
            int depth
    ) {
        return analyze(changedMethods, graph, index, depth, DEFAULT_LIMIT);
    }

    public List<ImpactedMethod> analyze(
            List<ChangedMethod> changedMethods,
            CallGraph graph,
            MethodIndex index,
            int depth,
            int limit
    ) {
        if (depth < 1) {
            throw new FatalReviewException("--depth deve ser >= 1.");
        }
        if (limit < 1) {
            throw new FatalReviewException("O limite de métodos impactados deve ser >= 1.");
        }
        Set<MethodId> changedIds = new LinkedHashSet<>();
        for (ChangedMethod changedMethod : changedMethods) {
            changedIds.add(changedMethod.id());
        }
        Set<MethodId> visited = new LinkedHashSet<>(changedIds);
        List<ImpactedMethod> impacted = new ArrayList<>();
        ArrayDeque<Seed> queue = new ArrayDeque<>();
        for (MethodId changedId : changedIds) {
            queue.add(new Seed(changedId, changedId, 0));
        }

        while (!queue.isEmpty() && impacted.size() < limit) {
            Seed seed = queue.removeFirst();
            if (seed.depth() >= depth) {
                continue;
            }
            for (MethodId caller : graph.callersOf(seed.method())) {
                if (!visited.add(caller)) {
                    continue;
                }
                int callerDepth = seed.depth() + 1;
                if (callerDepth < depth) {
                    queue.addLast(new Seed(caller, seed.root(), callerDepth));
                }
                if (changedIds.contains(caller)) {
                    continue;
                }
                Optional<MethodInfo> info = index.get(caller);
                if (info.isEmpty()) {
                    log.warn("Impacted caller {} has no indexed source", caller);
                    continue;
                }
                MethodInfo method = info.get();
                impacted.add(new ImpactedMethod(
                        method.id(),
                        method.filePath(),
                        method.signature(),
                        method.sourceCode(),
                        callerDepth,
                        seed.root()));
                log.info("Impacted caller: {}", method.id().stableId());
                if (impacted.size() >= limit) {
                    log.warn("Impacted method limit of {} reached", limit);
                    break;
                }
            }
        }
        return List.copyOf(impacted);
    }

    private record Seed(MethodId method, MethodId root, int depth) {
    }
}
