package br.edu.impactreview.output;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.llm.LlmCallMetadata;
import br.edu.impactreview.model.CallEdge;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ReviewComment;
import br.edu.impactreview.model.ReviewResult;
import br.edu.impactreview.service.ReviewRequest;
import br.edu.impactreview.service.ReviewRun;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReportWriter {

    public void write(Path reportPath, ReviewRun run) {
        try {
            if (reportPath.getParent() != null) {
                Files.createDirectories(reportPath.getParent());
            }
            Files.writeString(reportPath, render(run), StandardCharsets.UTF_8);
        } catch (IOException exception) {
            throw new FatalReviewException("Falha ao gravar " + reportPath + ": " + exception.getMessage());
        }
    }

    String render(ReviewRun run) {
        ReviewRequest request = run.request();
        StringBuilder out = new StringBuilder();
        out.append("# ImpactReview Report\n\n");
        out.append("This report lists the artifacts of both conditions. It does not decide whether C2 is better than C1.\n\n");

        out.append("## Run\n\n");
        out.append("- Repository: `").append(request.repo().toAbsolutePath().normalize()).append("`\n");
        out.append("- Base: `").append(request.base()).append("` (").append(run.baseHash()).append(")\n");
        out.append("- Head: `").append(request.head()).append("` (").append(run.headHash()).append(")\n");
        out.append("- Mode: `").append(request.mode().name().toLowerCase()).append("`\n");
        out.append("- Depth: ").append(request.depth()).append('\n');
        out.append("- Dry-run: ").append(request.dryRun()).append('\n');
        out.append("- Model: `").append(request.llmConfig().model()).append("`\n");
        out.append("- Temperature: ").append(request.llmConfig().temperature()).append('\n');
        out.append("- Java files changed: ").append(run.javaFileCount()).append('\n');
        out.append("- Non-Java files skipped: ").append(run.skippedNonJava()).append('\n');
        out.append("- Methods analyzed: ").append(run.methodsAnalyzed()).append('\n');
        out.append("- Call edges: ").append(run.callGraph().edgeCount()).append("\n\n");

        out.append("## Changed methods\n\n");
        if (run.changedMethods().isEmpty()) {
            out.append("None mapped from the diff.\n");
        }
        for (ChangedMethod method : run.changedMethods()) {
            out.append("- `").append(method.id().stableId()).append("` in `").append(method.filePath())
                    .append("` lines ").append(method.beginLine()).append('-').append(method.endLine()).append('\n');
        }
        out.append('\n');

        out.append("## Structural impact\n\n");
        if (run.impactedMethods().isEmpty()) {
            out.append("No callers outside the diff.\n");
        }
        for (ImpactedMethod method : run.impactedMethods()) {
            out.append("- ").append(shortName(method.id()));
            if (method.impactedBy() != null) {
                out.append(" -> ").append(shortName(method.impactedBy()));
            }
            out.append(" (depth ").append(method.depth()).append(", `").append(method.filePath()).append("`)\n");
        }
        out.append('\n');

        out.append("## Call graph edges\n\n");
        for (CallEdge edge : run.callGraph().edges()) {
            out.append("- `").append(edge.caller().stableId()).append("` CALLS `")
                    .append(edge.callee().stableId()).append("` (").append(edge.resolution()).append(")\n");
        }
        out.append('\n');

        appendResult(out, "C1 - Diff-only", run.promptC1(), run.resultC1(), request.dryRun());
        appendResult(out, "C2 - Diff + CIA", run.promptC2(), run.resultC2(), request.dryRun());
        return out.toString();
    }

    private void appendResult(StringBuilder out, String title, String prompt, ReviewResult result, boolean dryRun) {
        out.append("## ").append(title).append("\n\n");
        if (prompt == null) {
            out.append("Not executed.\n\n");
            return;
        }
        out.append("- Prompt chars: ").append(prompt.length()).append('\n');
        if (result == null) {
            out.append(dryRun ? "- LLM not called (dry-run).\n\n" : "- No result (call failed).\n\n");
            return;
        }
        out.append("- Parsed: ").append(result.parsed()).append('\n');
        if (result.error() != null) {
            out.append("- Error: ").append(result.error()).append('\n');
        }
        LlmCallMetadata metadata = result.metadata();
        if (metadata != null) {
            out.append("- Duration: ").append(metadata.durationMillis()).append(" ms\n");
            out.append("- Tokens in/out: ").append(metadata.inputTokens()).append('/').append(metadata.outputTokens()).append('\n');
        }
        int count = result.comments() == null ? 0 : result.comments().size();
        out.append("- Comments: ").append(count).append("\n\n");
        if (count > 0) {
            for (ReviewComment comment : result.comments()) {
                out.append("  - [").append(comment.severity()).append("/").append(comment.category()).append("] ");
                if (comment.file() != null) {
                    out.append('`').append(comment.file());
                    if (comment.line() != null) {
                        out.append(':').append(comment.line());
                    }
                    out.append("` ");
                }
                out.append(comment.message()).append('\n');
            }
            out.append('\n');
        }
    }

    private String shortName(MethodId id) {
        String type = id.typeName();
        int dot = type.lastIndexOf('.');
        String simple = dot >= 0 ? type.substring(dot + 1) : type;
        return simple + "." + id.methodName() + "()";
    }
}
