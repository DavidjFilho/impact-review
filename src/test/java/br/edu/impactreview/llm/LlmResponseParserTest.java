package br.edu.impactreview.llm;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LlmResponseParserTest {
    private final LlmResponseParser parser = new LlmResponseParser();

    @Test
    void parsesJsonAndFencedJson() {
        String json = """
                {"comments":[{"severity":"HIGH","category":"CONTRACT","file":"A.java","line":4,"message":"cents","reasoning":"caller adds the value","suggestion":"keep reais","related_method":"CheckoutService#calculateOrderTotal(3)"}]}
                """;
        LlmResponseParser.ParseOutcome plain = parser.parse(json);
        LlmResponseParser.ParseOutcome fenced = parser.parse("```json\n" + json + "\n```");

        assertTrue(plain.success());
        assertTrue(fenced.success());
        assertEquals("HIGH", plain.comments().get(0).severity());
        assertEquals("CheckoutService#calculateOrderTotal(3)", fenced.comments().get(0).relatedMethod());
        assertEquals(4, plain.comments().get(0).line());
    }

    @Test
    void acceptsAnEmptyCommentList() {
        LlmResponseParser.ParseOutcome outcome = parser.parse("{\"comments\":[]}");

        assertTrue(outcome.success());
        assertTrue(outcome.comments().isEmpty());
        assertNull(outcome.error());
    }

    @Test
    void reportsInvalidJsonWithoutHidingTheFailure() {
        LlmResponseParser.ParseOutcome invalid = parser.parse("this is not json");
        LlmResponseParser.ParseOutcome missing = parser.parse("{\"notes\":[]}");

        assertFalse(invalid.success());
        assertTrue(invalid.error().contains("JSON"));
        assertFalse(missing.success());
        assertTrue(missing.error().contains("comments"));
    }
}
