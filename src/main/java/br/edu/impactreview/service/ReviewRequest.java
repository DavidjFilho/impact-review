package br.edu.impactreview.service;

import br.edu.impactreview.llm.LlmConfig;
import br.edu.impactreview.model.ReviewMode;

import java.nio.file.Path;

public record ReviewRequest(
        Path repo,
        String base,
        String head,
        ReviewMode mode,
        int depth,
        boolean dryRun,
        Path outputDir,
        LlmConfig llmConfig
) {
}
