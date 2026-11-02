package br.edu.impactreview.model;

public record MethodId(String typeName, String methodName, int parameterCount) {
    public MethodId {
        if (typeName == null || typeName.isBlank()) {
            throw new IllegalArgumentException("typeName is required");
        }
        if (methodName == null || methodName.isBlank()) {
            throw new IllegalArgumentException("methodName is required");
        }
        if (parameterCount < 0) {
            throw new IllegalArgumentException("parameterCount must be >= 0");
        }
    }

    public String stableId() {
        return typeName + "#" + methodName + "(" + parameterCount + ")";
    }

    @Override
    public String toString() {
        return stableId();
    }
}
