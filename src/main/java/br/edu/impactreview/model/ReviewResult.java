package br.edu.impactreview.model;

import br.edu.impactreview.llm.LlmCallMetadata;

import java.util.List;

public record ReviewResult(
        List<ReviewComment> comments,
        String rawResponse,
        boolean parsed,
        String error,
        LlmCallMetadata metadata
) {
}
