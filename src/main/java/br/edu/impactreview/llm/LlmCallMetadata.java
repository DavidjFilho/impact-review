package br.edu.impactreview.llm;

public record LlmCallMetadata(
        String model,
        double temperature,
        long durationMillis,
        int systemPromptChars,
        int userPromptChars,
        Integer inputTokens,
        Integer outputTokens
) {
}
