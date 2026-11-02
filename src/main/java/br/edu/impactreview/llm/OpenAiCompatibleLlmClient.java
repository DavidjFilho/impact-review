package br.edu.impactreview.llm;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.model.ReviewResult;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class OpenAiCompatibleLlmClient implements LlmClient {
    private static final Logger log = LoggerFactory.getLogger(OpenAiCompatibleLlmClient.class);

    private final LlmConfig config;
    private final HttpClient httpClient;
    private final ObjectMapper mapper;
    private final LlmResponseParser parser;

    public OpenAiCompatibleLlmClient(LlmConfig config) {
        this(config, HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(30)).build());
    }

    OpenAiCompatibleLlmClient(LlmConfig config, HttpClient httpClient) {
        if (config.baseUrl() == null || config.baseUrl().isBlank()) {
            throw new FatalReviewException("LLM_BASE_URL não configurado.");
        }
        if (config.model() == null || config.model().isBlank()) {
            throw new FatalReviewException("LLM_MODEL não configurado.");
        }
        this.config = config;
        this.httpClient = httpClient;
        this.mapper = new ObjectMapper();
        this.parser = new LlmResponseParser();
    }

    @Override
    public ReviewResult review(String systemPrompt, String userPrompt) {
        long started = System.nanoTime();
        String responseBody = post(systemPrompt, userPrompt);
        long duration = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);
        try {
            JsonNode root = mapper.readTree(responseBody);
            String content = messageContent(root);
            String model = root.path("model").asText(config.model());
            Integer inputTokens = integerOrNull(root.path("usage"), "prompt_tokens");
            Integer outputTokens = integerOrNull(root.path("usage"), "completion_tokens");
            LlmCallMetadata metadata = new LlmCallMetadata(
                    model,
                    config.temperature(),
                    duration,
                    systemPrompt.length(),
                    userPrompt.length(),
                    inputTokens,
                    outputTokens);
            log.info(
                    "LLM model={} temperature={} durationMs={} systemChars={} userChars={} inputTokens={} outputTokens={}",
                    metadata.model(),
                    metadata.temperature(),
                    metadata.durationMillis(),
                    metadata.systemPromptChars(),
                    metadata.userPromptChars(),
                    metadata.inputTokens(),
                    metadata.outputTokens());
            LlmResponseParser.ParseOutcome outcome = parser.parse(content);
            if (!outcome.success()) {
                log.error("Invalid LLM JSON: {}", outcome.error());
            }
            return new ReviewResult(outcome.comments(), content, outcome.success(), outcome.error(), metadata);
        } catch (FatalReviewException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new FatalReviewException("Resposta do LLM ilegível: " + exception.getMessage());
        }
    }

    private String post(String systemPrompt, String userPrompt) {
        ObjectNode body = mapper.createObjectNode();
        body.put("model", config.model());
        body.put("temperature", config.temperature());
        body.putObject("response_format").put("type", "json_object");
        ArrayNode messages = body.putArray("messages");
        messages.addObject().put("role", "system").put("content", systemPrompt);
        messages.addObject().put("role", "user").put("content", userPrompt);
        try {
            HttpRequest.Builder request = HttpRequest.newBuilder()
                    .uri(endpoint())
                    .timeout(Duration.ofSeconds(180))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)));
            if (config.apiKey() != null && !config.apiKey().isBlank()) {
                request.header("Authorization", "Bearer " + config.apiKey());
            }
            HttpResponse<String> response = httpClient.send(request.build(), HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new FatalReviewException(
                        "Falha HTTP " + response.statusCode() + " ao chamar o LLM: " + abbreviate(response.body()));
            }
            return response.body();
        } catch (FatalReviewException exception) {
            throw exception;
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new FatalReviewException("Chamada ao LLM interrompida.");
        } catch (Exception exception) {
            throw new FatalReviewException("Falha ao chamar o LLM: " + exception.getMessage());
        }
    }

    private URI endpoint() {
        String base = config.baseUrl().endsWith("/")
                ? config.baseUrl().substring(0, config.baseUrl().length() - 1)
                : config.baseUrl();
        return URI.create(base + "/chat/completions");
    }

    private String messageContent(JsonNode root) {
        JsonNode content = root.path("choices").path(0).path("message").path("content");
        if (content.isMissingNode() || content.isNull()) {
            throw new FatalReviewException("A resposta do LLM não contém choices[0].message.content.");
        }
        if (content.isTextual()) {
            return content.asText();
        }
        if (content.isArray()) {
            StringBuilder builder = new StringBuilder();
            for (JsonNode part : content) {
                if (part.isTextual()) {
                    builder.append(part.asText());
                } else if (part.hasNonNull("text")) {
                    builder.append(part.get("text").asText());
                }
            }
            return builder.toString();
        }
        return content.toString();
    }

    private Integer integerOrNull(JsonNode parent, String field) {
        JsonNode node = parent.get(field);
        if (node == null || node.isNull() || !node.isNumber()) {
            return null;
        }
        return node.asInt();
    }

    private String abbreviate(String body) {
        if (body == null) {
            return "";
        }
        String trimmed = body.strip();
        return trimmed.length() <= 500 ? trimmed : trimmed.substring(0, 500) + "...";
    }
}
