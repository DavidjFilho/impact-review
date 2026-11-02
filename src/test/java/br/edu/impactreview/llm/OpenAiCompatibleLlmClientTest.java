package br.edu.impactreview.llm;

import br.edu.impactreview.model.ReviewResult;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OpenAiCompatibleLlmClientTest {
    private final ObjectMapper mapper = new ObjectMapper();
    private final List<RecordedRequest> requests = new ArrayList<>();
    private HttpServer server;

    @BeforeEach
    void startServer() throws IOException {
        requests.clear();
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", exchange -> {
            String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            requests.add(new RecordedRequest(exchange.getRequestHeaders().getFirst("Authorization"), body));
            JsonNode request = mapper.readTree(body);
            String user = request.path("messages").path(1).path("content").asText();
            String content = user.contains("INVALID")
                    ? "not-json"
                    : "{\"comments\":[]}";
            byte[] response = response(content);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, response.length);
            exchange.getResponseBody().write(response);
            exchange.close();
        });
        server.setExecutor(Executors.newSingleThreadExecutor());
        server.start();
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void omitsAuthorizationWhenTheKeyIsEmptyAndKeepsCallsIndependent() throws Exception {
        LlmConfig config = new LlmConfig(baseUrl(), "", "fake-model", 0.1);
        OpenAiCompatibleLlmClient client = new OpenAiCompatibleLlmClient(config);

        ReviewResult first = client.review("system", "only the diff");
        ReviewResult second = client.review("system", "diff plus STRUCTURAL IMPACT CONTEXT");

        assertTrue(first.parsed());
        assertTrue(second.parsed());
        assertEquals(2, requests.size());
        assertNull(requests.get(0).authorization());
        assertNull(requests.get(1).authorization());
        assertEquals("system", userField(requests.get(0).body(), 0));
        assertEquals("only the diff", userField(requests.get(0).body(), 1));
        assertEquals("diff plus STRUCTURAL IMPACT CONTEXT", userField(requests.get(1).body(), 1));
        assertFalse(requests.get(0).body().contains("STRUCTURAL IMPACT CONTEXT"));
        assertEquals(0.1, mapper.readTree(requests.get(0).body()).path("temperature").asDouble());
        assertEquals("fake-model", mapper.readTree(requests.get(0).body()).path("model").asText());
        assertEquals(3, first.metadata().inputTokens());
        assertEquals(1, first.metadata().outputTokens());
    }

    @Test
    void sendsBearerTokenAndPreservesInvalidJson() {
        LlmConfig config = new LlmConfig(baseUrl(), "secret", "fake-model", 0.1);
        OpenAiCompatibleLlmClient client = new OpenAiCompatibleLlmClient(config);

        ReviewResult result = client.review("system", "INVALID response please");

        assertEquals("Bearer secret", requests.get(0).authorization());
        assertFalse(result.parsed());
        assertEquals("not-json", result.rawResponse());
        assertTrue(result.error().contains("JSON"));
    }

    private byte[] response(String content) throws IOException {
        ObjectNode root = mapper.createObjectNode();
        root.put("model", "fake-model");
        root.putArray("choices").addObject().putObject("message").put("role", "assistant").put("content", content);
        root.putObject("usage").put("prompt_tokens", 3).put("completion_tokens", 1);
        return mapper.writeValueAsBytes(root);
    }

    private String userField(String body, int index) throws IOException {
        return mapper.readTree(body).path("messages").path(index).path("content").asText();
    }

    private String baseUrl() {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1";
    }

    private record RecordedRequest(String authorization, String body) {
    }
}
