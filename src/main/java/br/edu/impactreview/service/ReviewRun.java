package br.edu.impactreview.service;

import br.edu.impactreview.analysis.CallGraph;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.ReviewResult;

import java.util.List;

public record ReviewRun(
        ReviewRequest request,
        String baseHash,
        String headHash,
        String diff,
        int javaFileCount,
        int skippedNonJava,
        List<ChangedMethod> changedMethods,
        CallGraph callGraph,
        int methodsAnalyzed,
        List<ImpactedMethod> impactedMethods,
        String impactContext,
        String systemPrompt,
        String promptC1,
        String promptC2,
        ReviewResult resultC1,
        ReviewResult resultC2
) {
}
