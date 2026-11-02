package br.edu.impactreview.output;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.model.CallEdge;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ReviewResult;
import br.edu.impactreview.service.ReviewRun;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ArtifactWriter {
    private final ObjectMapper mapper = new ObjectMapper().enable(SerializationFeature.INDENT_OUTPUT);

    public void write(Path outputDir, ReviewRun run) {
        try {
            Files.createDirectories(outputDir);
            writeText(outputDir.resolve("diff.patch"), run.diff());
            writeJson(outputDir.resolve("changed-methods.json"), changedMethods(run));
            writeJson(outputDir.resolve("call-graph.json"), callGraph(run));
            writeJson(outputDir.resolve("impacted-methods.json"), impactedMethods(run));
            writeText(outputDir.resolve("impact-context.txt"), run.impactContext());
            writeIfPresent(outputDir.resolve("prompt-c1.txt"), run.promptC1());
            writeIfPresent(outputDir.resolve("prompt-c2.txt"), run.promptC2());
            writeResult(outputDir, "c1", run.resultC1());
            writeResult(outputDir, "c2", run.resultC2());
        } catch (IOException exception) {
            throw new FatalReviewException("Falha ao gravar artefatos em " + outputDir + ": " + exception.getMessage());
        }
    }

    private ArrayNode changedMethods(ReviewRun run) {
        ArrayNode array = mapper.createArrayNode();
        for (ChangedMethod method : run.changedMethods()) {
            ObjectNode node = array.addObject();
            node.put("id", method.id().stableId());
            node.put("file", method.filePath());
            node.put("beginLine", method.beginLine());
            node.put("endLine", method.endLine());
            node.put("signature", method.signature());
            node.put("source", method.sourceCode());
        }
        return array;
    }

    private ObjectNode callGraph(ReviewRun run) {
        ObjectNode root = mapper.createObjectNode();
        root.put("methodsAnalyzed", run.methodsAnalyzed());
        root.put("edgeCount", run.callGraph().edgeCount());
        ArrayNode edges = root.putArray("edges");
        for (CallEdge edge : run.callGraph().edges()) {
            ObjectNode node = edges.addObject();
            node.put("caller", edge.caller().stableId());
            node.put("callee", edge.callee().stableId());
            node.put("relation", "CALLS");
            node.put("resolution", edge.resolution().name());
        }
        return root;
    }

    private ArrayNode impactedMethods(ReviewRun run) {
        ArrayNode array = mapper.createArrayNode();
        for (ImpactedMethod method : run.impactedMethods()) {
            ObjectNode node = array.addObject();
            node.put("id", method.id().stableId());
            node.put("file", method.filePath());
            node.put("signature", method.signature());
            node.put("depth", method.depth());
            MethodId origin = method.impactedBy();
            node.put("impactedBy", origin == null ? null : origin.stableId());
            node.put("source", method.sourceCode());
        }
        return array;
    }

    private void writeResult(Path outputDir, String condition, ReviewResult result) throws IOException {
        if (result == null) {
            return;
        }
        writeIfPresent(outputDir.resolve("raw-" + condition + ".txt"), result.rawResponse());
        ObjectNode root = mapper.createObjectNode();
        root.put("condition", condition.toUpperCase());
        root.put("parsed", result.parsed());
        root.put("error", result.error());
        root.set("comments", mapper.valueToTree(result.comments() == null ? List.of() : result.comments()));
        root.set("metadata", mapper.valueToTree(result.metadata()));
        writeJson(outputDir.resolve("review-" + condition + ".json"), root);
    }

    private void writeIfPresent(Path path, String content) throws IOException {
        if (content != null) {
            writeText(path, content);
        }
    }

    private void writeText(Path path, String content) throws IOException {
        Files.writeString(path, content == null ? "" : content, StandardCharsets.UTF_8);
    }

    private void writeJson(Path path, Object value) throws IOException {
        mapper.writeValue(path.toFile(), value);
    }
}
