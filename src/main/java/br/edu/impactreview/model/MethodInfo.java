package br.edu.impactreview.model;

public record MethodInfo(
        MethodId id,
        String filePath,
        int beginLine,
        int endLine,
        String signature,
        String sourceCode
) {
}
