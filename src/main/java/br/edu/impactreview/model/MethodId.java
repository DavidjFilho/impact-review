package br.edu.impactreview.model;

import java.util.List;

public record MethodId(String typeName, String methodName, List<String> parameterTypes) {
    public MethodId {
        if (typeName == null || typeName.isBlank()) {
            throw new IllegalArgumentException("typeName is required");
        }
        if (methodName == null || methodName.isBlank()) {
            throw new IllegalArgumentException("methodName is required");
        }
        if (parameterTypes == null) {
            parameterTypes = List.of();
        } else {
            for (String parameterType : parameterTypes) {
                if (parameterType == null || parameterType.isBlank()) {
                    throw new IllegalArgumentException("parameterTypes must not contain null or blank entries");
                }
            }
            parameterTypes = List.copyOf(parameterTypes);
        }
    }

    public int parameterCount() {
        return parameterTypes.size();
    }

    public String stableId() {
        return typeName + "#" + methodName + "(" + String.join(",", parameterTypes) + ")";
    }

    @Override
    public String toString() {
        return stableId();
    }
}
