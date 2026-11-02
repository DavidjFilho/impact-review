package br.edu.impactreview.prompt;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReviewPromptBuilderTest {
    @Test
    void c1DoesNotContainCheckoutServiceAndC2Does() {
        String diff = """
                diff --git a/src/main/java/com/example/ShippingService.java b/src/main/java/com/example/ShippingService.java
                +    public int calculateFee(double weightKg, double distanceKm) {
                +        return (int) (((weightKg * 1.5) + (distanceKm * 0.1)) * 100);
                """;
        String context = """
                STRUCTURAL IMPACT CONTEXT

                Changed method:
                com.example.ShippingService#calculateFee(2)

                Impacted caller outside the diff:

                File:
                src/main/java/com/example/CheckoutService.java

                Method:
                com.example.CheckoutService#calculateOrderTotal(3)

                Relationship:
                CheckoutService.calculateOrderTotal()
                CALLS
                ShippingService.calculateFee()
                """;

        ReviewPromptBuilder builder = new ReviewPromptBuilder();
        String c1 = builder.buildC1(diff);
        String c2 = builder.buildC2(diff, context);

        assertFalse(c1.contains("CheckoutService"));
        assertFalse(c1.contains("STRUCTURAL IMPACT CONTEXT"));
        assertFalse(c1.contains("calculateOrderTotal"));
        assertTrue(c2.contains("CheckoutService"));
        assertTrue(c2.contains("STRUCTURAL IMPACT CONTEXT"));
        assertTrue(c2.contains("calculateOrderTotal"));
        assertTrue(c1.contains("calculateFee"));
        assertTrue(c2.contains("calculateFee"));
        assertEquals(builder.systemPrompt(), ReviewPromptBuilder.SYSTEM_PROMPT);
        assertTrue(builder.systemPrompt().contains("You are a senior Java code reviewer."));
        assertTrue(builder.systemPrompt().contains("Return only valid JSON."));
    }
}
