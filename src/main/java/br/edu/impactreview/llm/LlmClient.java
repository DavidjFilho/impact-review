package br.edu.impactreview.llm;

import br.edu.impactreview.model.ReviewResult;

public interface LlmClient {
    ReviewResult review(String systemPrompt, String userPrompt);
}
