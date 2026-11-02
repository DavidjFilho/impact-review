package br.edu.impactreview.model;

public record ImpactedMethod(
        MethodId id,
        String filePath,
        String signature,
        String sourceCode,
        int depth,
        MethodId impactedBy
) {
}
