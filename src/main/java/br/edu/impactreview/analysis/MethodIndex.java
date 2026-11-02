package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.MethodInfo;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public final class MethodIndex {
    private final Map<MethodId, MethodInfo> byId = new LinkedHashMap<>();
    private final Map<String, List<MethodInfo>> byNameAndArity = new LinkedHashMap<>();

    public boolean add(MethodInfo info) {
        if (byId.containsKey(info.id())) {
            return false;
        }
        byId.put(info.id(), info);
        byNameAndArity.computeIfAbsent(key(info.id()), ignored -> new ArrayList<>()).add(info);
        return true;
    }

    public Optional<MethodInfo> get(MethodId id) {
        return Optional.ofNullable(byId.get(id));
    }

    public List<MethodInfo> find(String methodName, int parameterCount) {
        return List.copyOf(byNameAndArity.getOrDefault(key(methodName, parameterCount), List.of()));
    }

    public int size() {
        return byId.size();
    }

    public Collection<MethodInfo> all() {
        return byId.values();
    }

    private String key(MethodId id) {
        return key(id.methodName(), id.parameterCount());
    }

    private String key(String methodName, int parameterCount) {
        return methodName + "#" + parameterCount;
    }
}
