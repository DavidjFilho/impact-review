package br.edu.impactreview.llm;

import br.edu.impactreview.FatalReviewException;

public record LlmConfig(String baseUrl, String apiKey, String model, double temperature) {
    public static final String DEFAULT_BASE_URL = "https://ollama.com/v1";
    public static final String DEFAULT_MODEL = "qwen2.5-coder:32b";
    public static final double DEFAULT_TEMPERATURE = 0.1;

    public static LlmConfig defaults() {
        return new LlmConfig(DEFAULT_BASE_URL, "", DEFAULT_MODEL, DEFAULT_TEMPERATURE);
    }

    public static LlmConfig fromEnvironment() {
        String temperature = getenv("REVIEWER_TEMPERATURE", getenv("LLM_TEMPERATURE", Double.toString(DEFAULT_TEMPERATURE)));
        try {
            return new LlmConfig(
                    getenv("REVIEWER_BASE_URL", getenv("LLM_BASE_URL", DEFAULT_BASE_URL)),
                    getenv("REVIEWER_API_KEY", getenv("LLM_API_KEY", getenv("OLLAMA_API_KEY", ""))),
                    getenv("REVIEWER_MODEL", getenv("LLM_MODEL", DEFAULT_MODEL)),
                    Double.parseDouble(temperature));
        } catch (NumberFormatException exception) {
            throw new FatalReviewException("LLM_TEMPERATURE inválida: " + temperature);
        }
    }

    private static String getenv(String name, String defaultValue) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            return defaultValue;
        }
        return value.trim();
    }
}
