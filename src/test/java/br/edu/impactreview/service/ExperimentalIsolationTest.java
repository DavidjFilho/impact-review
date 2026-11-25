package br.edu.impactreview.service;

import br.edu.impactreview.llm.LlmConfig;
import br.edu.impactreview.model.ReviewMode;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.net.httpserver.HttpServer;
import org.eclipse.jgit.api.Git;
import org.eclipse.jgit.lib.PersonIdent;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExperimentalIsolationTest {
    private static final String CENTS = """
            package com.example;

            public class ShippingService {
                public int calculateFee(double weightKg, double distanceKm) {
                    return (int) (((weightKg * 1.5) + (distanceKm * 0.1)) * 100);
                }
            }
            """;

    private final ObjectMapper mapper = new ObjectMapper();
    private final List<String> requestBodies = new ArrayList<>();
    private HttpServer server;

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void dryRunKeepsCheckoutServiceOutOfC1(@TempDir Path temp) throws Exception {
        Path repo = prepareRepository(temp.resolve("repo"));
        Path output = temp.resolve("output");

        ReviewRun run = new ReviewService().execute(request(repo, output, ReviewMode.BOTH, true, LlmConfig.defaults()));

        String promptC1 = Files.readString(output.resolve("prompt-c1.txt"));
        String promptC2 = Files.readString(output.resolve("prompt-c2.txt"));
        String changed = Files.readString(output.resolve("changed-methods.json"));
        String impacted = Files.readString(output.resolve("impacted-methods.json"));
        String report = Files.readString(output.resolve("report.md"));
        String diff = Files.readString(output.resolve("diff.patch"));

        assertFalse(promptC1.contains("CheckoutService"));
        assertFalse(promptC1.contains("calculateOrderTotal"));
        assertFalse(promptC1.contains("STRUCTURAL IMPACT CONTEXT"));
        assertTrue(promptC2.contains("CheckoutService"));
        assertTrue(promptC2.contains("calculateOrderTotal"));
        assertTrue(promptC2.contains("CALLS"));
        assertTrue(diff.contains("ShippingService"));
        assertFalse(diff.contains("CheckoutService"));
        assertTrue(changed.contains("com.example.ShippingService#calculateFee(double,double)"));
        assertTrue(impacted.contains("com.example.CheckoutService#calculateOrderTotal(double,double,double)"));
        assertTrue(report.contains("calculateOrderTotal()"));
        assertTrue(report.contains("calculateFee()"));
        assertTrue(report.contains("does not decide whether C2 is better than C1"));
        assertFalse(Files.exists(output.resolve("review-c1.json")));
        assertFalse(Files.exists(output.resolve("review-c2.json")));
        assertEquals(1, run.impactedMethods().size());
        assertTrue(requestBodies.isEmpty());
    }

    @Test
    void livePipelineUsesIndependentCalls(@TempDir Path temp) throws Exception {
        startServer();
        Path repo = prepareRepository(temp.resolve("repo"));
        Path output = temp.resolve("output");
        LlmConfig config = new LlmConfig(baseUrl(), "", "fake-model", 0.1);

        new ReviewService().execute(request(repo, output, ReviewMode.BOTH, false, config));

        assertEquals(2, requestBodies.size());
        String firstUser = userPrompt(requestBodies.get(0));
        String secondUser = userPrompt(requestBodies.get(1));
        String firstSystem = systemPrompt(requestBodies.get(0));
        String secondSystem = systemPrompt(requestBodies.get(1));
        assertEquals(firstSystem, secondSystem);
        assertFalse(firstUser.contains("CheckoutService"));
        assertTrue(secondUser.contains("CheckoutService"));
        assertFalse(firstUser.contains(secondUser) && secondUser.contains("STRUCTURAL IMPACT CONTEXT") && firstUser.contains("STRUCTURAL IMPACT CONTEXT"));
        assertTrue(Files.readString(output.resolve("review-c1.json")).contains("from-c1"));
        assertTrue(Files.readString(output.resolve("review-c2.json")).contains("from-c2"));
        assertTrue(Files.readString(output.resolve("raw-c1.txt")).contains("from-c1"));
        assertTrue(Files.readString(output.resolve("raw-c2.txt")).contains("from-c2"));
    }

    @Test
    void diffModeDoesNotCallTheSecondCondition(@TempDir Path temp) throws Exception {
        startServer();
        Path repo = prepareRepository(temp.resolve("repo"));
        Path output = temp.resolve("output");
        LlmConfig config = new LlmConfig(baseUrl(), "", "fake-model", 0.1);

        new ReviewService().execute(request(repo, output, ReviewMode.DIFF, false, config));

        assertEquals(1, requestBodies.size());
        assertFalse(userPrompt(requestBodies.get(0)).contains("CheckoutService"));
        assertTrue(Files.exists(output.resolve("review-c1.json")));
        assertFalse(Files.exists(output.resolve("review-c2.json")));
        assertFalse(Files.exists(output.resolve("prompt-c2.txt")));
    }

    private void startServer() throws IOException {
        requestBodies.clear();
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", exchange -> {
            String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            requestBodies.add(body);
            String user = userPrompt(body);
            String marker = user.contains("STRUCTURAL IMPACT CONTEXT") ? "from-c2" : "from-c1";
            String content = """
                    {"comments":[{"severity":"HIGH","category":"CONTRACT","file":"src/main/java/com/example/ShippingService.java","line":4,"message":"%s","reasoning":"evidence","suggestion":"restore the contract","related_method":"com.example.ShippingService#calculateFee(2)"}]}
                    """.formatted(marker);
            byte[] response = chatResponse(content);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, response.length);
            exchange.getResponseBody().write(response);
            exchange.close();
        });
        server.setExecutor(Executors.newSingleThreadExecutor());
        server.start();
    }

    private byte[] chatResponse(String content) throws IOException {
        ObjectNode root = mapper.createObjectNode();
        root.put("model", "fake-model");
        root.putArray("choices").addObject().putObject("message").put("role", "assistant").put("content", content);
        root.putObject("usage").put("prompt_tokens", 11).put("completion_tokens", 7);
        return mapper.writeValueAsBytes(root);
    }

    private String userPrompt(String body) throws IOException {
        return mapper.readTree(body).path("messages").path(1).path("content").asText();
    }

    private String systemPrompt(String body) throws IOException {
        return mapper.readTree(body).path("messages").path(0).path("content").asText();
    }

    private String baseUrl() {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1";
    }

    private ReviewRequest request(Path repo, Path output, ReviewMode mode, boolean dryRun, LlmConfig config) {
        return new ReviewRequest(repo, "HEAD~1", "HEAD", mode, 1, dryRun, output, config);
    }

    private Path prepareRepository(Path repo) throws Exception {
        copy(Path.of("samples", "ecommerce-template"), repo);
        PersonIdent ident = new PersonIdent("ImpactReview Demo", "demo@impactreview.local");
        try (Git git = Git.init().setDirectory(repo.toFile()).call()) {
            git.add().addFilepattern(".").call();
            git.commit().setMessage("BASE").setAuthor(ident).setCommitter(ident).call();
            Files.writeString(repo.resolve("src/main/java/com/example/ShippingService.java"), CENTS);
            git.add().addFilepattern(".").call();
            git.commit().setMessage("HEAD").setAuthor(ident).setCommitter(ident).call();
        }
        return repo;
    }

    private void copy(Path source, Path target) throws IOException {
        try (Stream<Path> walk = Files.walk(source)) {
            for (Path path : walk.toList()) {
                Path destination = target.resolve(source.relativize(path));
                if (Files.isDirectory(path)) {
                    Files.createDirectories(destination);
                } else {
                    Files.createDirectories(destination.getParent());
                    Files.copy(path, destination);
                }
            }
        }
    }
}
