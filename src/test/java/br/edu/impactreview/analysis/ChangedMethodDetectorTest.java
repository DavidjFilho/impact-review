package br.edu.impactreview.analysis;

import br.edu.impactreview.git.ChangedLine;
import br.edu.impactreview.model.ChangedMethod;
import com.github.javaparser.JavaParser;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChangedMethodDetectorTest {
    @Test
    void mapsChangedLinesToTheIntersectingMethod() {
        String source = """
                package com.example;

                public class ShippingService {
                    public double calculateFee(double weightKg, double distanceKm) {
                        return (weightKg * 1.5) + (distanceKm * 0.1);
                    }
                }
                """;
        int returnLine = lineContaining(source, "return");

        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                List.of(new ChangedLine("src/main/java/com/example/ShippingService.java", returnLine, returnLine)),
                path -> source,
                new JavaParser());

        assertEquals(1, changed.size());
        ChangedMethod method = changed.get(0);
        assertEquals("com.example.ShippingService#calculateFee(double,double)", method.id().stableId());
        assertEquals("src/main/java/com/example/ShippingService.java", method.filePath());
        assertTrue(method.sourceCode().contains("calculateFee"));
        assertTrue(method.beginLine() <= returnLine && method.endLine() >= returnLine);
    }

    @Test
    void identifiesOnlyTheModifiedOverloadWhenTwoOverloadsHaveSameArity() {
        String source = """
                package com.example;

                public class Formatter {
                    public String format(int value) {
                        return Integer.toString(value);
                    }

                    public String format(String value) {
                        return value.trim();
                    }
                }
                """;
        int trimLine = lineContaining(source, "trim");

        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                List.of(new ChangedLine("src/main/java/com/example/Formatter.java", trimLine, trimLine)),
                path -> source,
                new JavaParser());

        assertEquals(1, changed.size());
        assertEquals("com.example.Formatter#format(java.lang.String)", changed.get(0).id().stableId());
    }

    @Test
    void keepsOnlyTheInnermostMethod() {
        String source = """
                package com.example;

                public class Outer {
                    public void outer() {
                        class Inner {
                            void inner() {
                                int value = 1;
                            }
                        }
                    }
                }
                """;
        int changedLine = lineContaining(source, "int value");

        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                List.of(new ChangedLine("Outer.java", changedLine, changedLine)),
                path -> source,
                new JavaParser());

        assertEquals(1, changed.size());
        assertEquals("com.example.Outer.Inner#inner()", changed.get(0).id().stableId());
    }

    @Test
    void warnsAndSkipsLinesOutsideMethods() {
        String source = """
                package com.example;

                public class ShippingService {
                    public double calculateFee(double weightKg, double distanceKm) {
                        return 1;
                    }
                }
                """;

        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                List.of(new ChangedLine("ShippingService.java", 1, 1)),
                path -> source,
                new JavaParser());

        assertTrue(changed.isEmpty());
    }

    private int lineContaining(String source, String snippet) {
        String[] lines = source.split("\\R");
        for (int index = 0; index < lines.length; index++) {
            if (lines[index].contains(snippet)) {
                return index + 1;
            }
        }
        throw new IllegalArgumentException(snippet);
    }
}
