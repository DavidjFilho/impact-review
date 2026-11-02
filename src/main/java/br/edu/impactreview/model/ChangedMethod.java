package br.edu.impactreview.model;

public record ChangedMethod(
        MethodId id,
        String filePath,
        int beginLine,
        int endLine,
        String signature,
        String sourceCode
) {
}
