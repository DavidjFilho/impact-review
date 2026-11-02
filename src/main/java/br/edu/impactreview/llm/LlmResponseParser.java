package br.edu.impactreview.llm;

import br.edu.impactreview.model.ReviewComment;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.ArrayList;
import java.util.List;

public final class LlmResponseParser {
    private final ObjectMapper mapper;

    public LlmResponseParser() {
        this.mapper = new ObjectMapper()
                .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
    }

    public ParseOutcome parse(String raw) {
        if (raw == null || raw.isBlank()) {
            return new ParseOutcome(List.of(), false, "O LLM devolveu uma resposta vazia.");
        }
        String json = stripFences(raw);
        try {
            JsonNode root = mapper.readTree(json);
            if (!root.isObject() || !root.has("comments") || root.get("comments").isNull()) {
                return new ParseOutcome(List.of(), false, "JSON sem o campo comments.");
            }
            if (!root.get("comments").isArray()) {
                return new ParseOutcome(List.of(), false, "O campo comments não é uma lista.");
            }
            ReviewPayload payload = mapper.treeToValue(root, ReviewPayload.class);
            List<ReviewComment> comments = payload.comments == null ? List.of() : payload.comments;
            return new ParseOutcome(List.copyOf(comments), true, null);
        } catch (Exception exception) {
            return new ParseOutcome(List.of(), false, "Resposta do LLM não é JSON válido: " + exception.getMessage());
        }
    }

    static String stripFences(String raw) {
        String trimmed = raw.trim();
        if (!trimmed.startsWith("```")) {
            return trimmed;
        }
        int firstLine = trimmed.indexOf('\n');
        if (firstLine < 0) {
            return trimmed;
        }
        trimmed = trimmed.substring(firstLine + 1);
        int fence = trimmed.lastIndexOf("```");
        if (fence >= 0) {
            trimmed = trimmed.substring(0, fence);
        }
        return trimmed.trim();
    }

    public record ParseOutcome(List<ReviewComment> comments, boolean success, String error) {
    }

    public static class ReviewPayload {
        public List<ReviewComment> comments = new ArrayList<>();
    }
}
