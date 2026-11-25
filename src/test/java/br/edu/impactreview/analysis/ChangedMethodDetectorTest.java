package br.edu.impactreview.analysis;

import br.edu.impactreview.git.ChangedLine;
import br.edu.impactreview.git.DiffParser;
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

    @Test
    void mapsDeletionOnlyConditionalBlockToExactOverloadLikeTime15() {
        String headSource = """
                package org.joda.time.field;

                public class FieldUtils {
                    public static long safeMultiply(long val1, int val2) {
                        switch (val2) {
                            case -1:
                                return -val1;
                            case 0:
                                return 0L;
                            default:
                                return val1 * val2;
                        }
                    }

                    public static long safeMultiply(long val1, long val2) {
                        return val1 * val2;
                    }
                }
                """;
        String patch = """
                diff --git a/src/main/java/org/joda/time/field/FieldUtils.java b/src/main/java/org/joda/time/field/FieldUtils.java
                --- a/src/main/java/org/joda/time/field/FieldUtils.java
                +++ b/src/main/java/org/joda/time/field/FieldUtils.java
                @@ -4,9 +4,6 @@ public class FieldUtils {
                     public static long safeMultiply(long val1, int val2) {
                         switch (val2) {
                             case -1:
                -                if (val1 == Long.MIN_VALUE) {
                -                    throw new ArithmeticException("overflow");
                -                }
                                 return -val1;
                             case 0:
                                 return 0L;
                """;

        List<ChangedLine> changedLines = new DiffParser().parse(patch);
        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                changedLines,
                path -> headSource,
                new JavaParser());

        assertEquals(1, changed.size());
        assertEquals("org.joda.time.field.FieldUtils#safeMultiply(long,int)", changed.get(0).id().stableId());
    }

    @Test
    void mapsSplitDeletionBlocksInsideSameMethodOnceLikeTime14() {
        String headSource = """
                package org.joda.time.chrono;

                public class BasicMonthOfYearDateTimeField {
                    public int[] add(Object partial, int fieldIndex, int[] values, int valueToAdd) {
                        if (valueToAdd == 0) {
                            return values;
                        }
                        // month is largest field and being added to, such as month-day
                        return values;
                    }
                }
                """;
        String patch = """
                diff --git a/src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java b/src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java
                --- a/src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java
                +++ b/src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java
                @@ -5,12 +5,7 @@ public class BasicMonthOfYearDateTimeField {
                         if (valueToAdd == 0) {
                             return values;
                         }
                -        if (fieldIndex == 0) {
                         // month is largest field and being added to, such as month-day
                -            int curMonth0 = 0;
                -            int newMonth = 1;
                -            return values;
                -        }
                         return values;
                     }
                 }
                """;

        List<ChangedLine> changedLines = new DiffParser().parse(patch);
        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                changedLines,
                path -> headSource,
                new JavaParser());

        assertEquals(1, changed.size());
        assertEquals(
                "org.joda.time.chrono.BasicMonthOfYearDateTimeField#add(java.lang.Object,int,int[],int)",
                changed.get(0).id().stableId());
    }

    @Test
    void mapsDeletionsAtMethodBodyBoundariesWithoutSpillingToNeighbors() {
        String headSource = """
                package com.example;

                public class Boundary {
                    public void first() {
                    }
                    public void second() {
                        keep();
                    }
                }
                """;
        String patch = """
                diff --git a/src/main/java/com/example/Boundary.java b/src/main/java/com/example/Boundary.java
                --- a/src/main/java/com/example/Boundary.java
                +++ b/src/main/java/com/example/Boundary.java
                @@ -3,8 +3,6 @@ package com.example;
                 public class Boundary {
                     public void first() {
                -        onlyStatement();
                     }
                     public void second() {
                -        removedFirstStatement();
                         keep();
                     }
                 }
                """;

        List<ChangedLine> changedLines = new DiffParser().parse(patch);
        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                changedLines,
                path -> headSource,
                new JavaParser());

        assertEquals(
                List.of("com.example.Boundary#first()", "com.example.Boundary#second()"),
                changed.stream().map(method -> method.id().stableId()).toList());
    }

    @Test
    void doesNotMisattributeDeletedMethodOrDeletedFieldToAdjacentMethods() {
        String headSource = """
                package com.example;

                public class Service {
                    public void before() {
                        work();
                    }
                    public void after() {
                        other();
                    }
                }
                """;
        String patchDeletingMethod = """
                diff --git a/src/main/java/com/example/Service.java b/src/main/java/com/example/Service.java
                --- a/src/main/java/com/example/Service.java
                +++ b/src/main/java/com/example/Service.java
                @@ -4,9 +4,6 @@ public class Service {
                     public void before() {
                         work();
                     }
                -    public void removedMethod() {
                -        obsolete();
                -    }
                     public void after() {
                         other();
                     }
                """;
        String patchDeletingField = """
                diff --git a/src/main/java/com/example/Service.java b/src/main/java/com/example/Service.java
                --- a/src/main/java/com/example/Service.java
                +++ b/src/main/java/com/example/Service.java
                @@ -4,7 +4,6 @@ public class Service {
                     public void before() {
                         work();
                     }
                -    private static final long OBSOLETE_CONST = 1L;
                     public void after() {
                         other();
                     }
                """;

        DiffParser parser = new DiffParser();
        ChangedMethodDetector detector = new ChangedMethodDetector();

        assertTrue(detector.detect(parser.parse(patchDeletingMethod), path -> headSource, new JavaParser()).isEmpty());
        assertTrue(detector.detect(parser.parse(patchDeletingField), path -> headSource, new JavaParser()).isEmpty());
    }

    @Test
    void mapsBothDeletionAndAdditionInMixedHunk() {
        String headSource = """
                package com.example;

                public class Mixed {
                    public void alpha() {
                    }
                    public void beta() {
                        added();
                    }
                }
                """;
        String patch = """
                diff --git a/src/main/java/com/example/Mixed.java b/src/main/java/com/example/Mixed.java
                --- a/src/main/java/com/example/Mixed.java
                +++ b/src/main/java/com/example/Mixed.java
                @@ -3,7 +3,7 @@ package com.example;
                 public class Mixed {
                     public void alpha() {
                -        removed();
                     }
                     public void beta() {
                +        added();
                     }
                 }
                """;

        List<ChangedLine> changedLines = new DiffParser().parse(patch);
        List<ChangedMethod> changed = new ChangedMethodDetector().detect(
                changedLines,
                path -> headSource,
                new JavaParser());

        assertEquals(
                List.of("com.example.Mixed#alpha()", "com.example.Mixed#beta()"),
                changed.stream().map(method -> method.id().stableId()).toList());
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
