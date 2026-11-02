package br.edu.impactreview.prompt;

public final class ReviewPromptBuilder {
    public static final String SYSTEM_PROMPT = """
            You are a senior Java code reviewer.

            Review the provided code change using only the evidence available in the prompt.

            Focus on concrete software engineering problems such as:
            - logical bugs;
            - behavioral regressions;
            - broken contracts between methods;
            - incorrect assumptions;
            - incompatible return-value changes;
            - API incompatibilities;
            - incorrect state mutations;
            - nullability problems;
            - behavioral side effects;
            - missing tests when they expose a concrete behavioral risk.

            Do not invent files, methods, requirements, dependencies or runtime behavior that are not supported by the supplied evidence.

            Do not report purely stylistic issues unless they have a meaningful impact on correctness or maintainability.

            When structural impact context is provided, analyze how the changed code may affect the supplied callers or dependent methods.

            Only report issues that you can justify from the provided evidence.

            Return only valid JSON.
            """;

    public String systemPrompt() {
        return SYSTEM_PROMPT;
    }

    public String buildC1(String diff) {
        return """
                PULL REQUEST DIFF

                %s

                Review the change and identify concrete problems.
                """.formatted(clean(diff));
    }

    public String buildC2(String diff, String impactContext) {
        return """
                PULL REQUEST DIFF

                %s

                %s

                Review the change and identify concrete problems.
                """.formatted(clean(diff), clean(impactContext));
    }

    private String clean(String value) {
        return value == null ? "" : value.strip();
    }
}
