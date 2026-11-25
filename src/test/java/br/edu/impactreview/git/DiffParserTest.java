package br.edu.impactreview.git;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DiffParserTest {
    @Test
    void parsesAddedLinesAndIgnoresNonJavaAndDeletedFiles() {
        String patch = """
                diff --git a/src/main/java/com/example/ShippingService.java b/src/main/java/com/example/ShippingService.java
                index 1111111..2222222 100644
                --- a/src/main/java/com/example/ShippingService.java
                +++ b/src/main/java/com/example/ShippingService.java
                @@ -1,6 +1,6 @@
                 package com.example;
                \s
                 public class ShippingService {
                -    public double calculateFee(double weightKg, double distanceKm) {
                -        return (weightKg * 1.5) + (distanceKm * 0.1);
                +    public int calculateFee(double weightKg, double distanceKm) {
                +        return (int) (((weightKg * 1.5) + (distanceKm * 0.1)) * 100);
                     }
                 }
                diff --git a/README.md b/README.md
                index 3333333..4444444 100644
                --- a/README.md
                +++ b/README.md
                @@ -1 +1 @@
                -old
                +new
                diff --git a/src/main/java/com/example/Removed.java b/src/main/java/com/example/Removed.java
                deleted file mode 100644
                --- a/src/main/java/com/example/Removed.java
                +++ /dev/null
                @@ -1,3 +0,0 @@
                -package com.example;
                -
                -class Removed {}
                """;

        List<ChangedLine> lines = new DiffParser().parse(patch);

        assertEquals(1, lines.size());
        assertEquals("src/main/java/com/example/ShippingService.java", lines.get(0).filePath());
        assertEquals(4, lines.get(0).startLine());
        assertEquals(5, lines.get(0).endLine());
        assertFalse(lines.get(0).isDeletion());
    }

    @Test
    void keepsSeparateRangesWhenContextBreaksThem() {
        String patch = """
                diff --git a/src/A.java b/src/A.java
                --- a/src/A.java
                +++ b/src/A.java
                @@ -1,5 +1,6 @@
                 class A {
                +    int added;
                     void first() {
                +        int local = 1;
                     }
                 }
                """;

        List<ChangedLine> lines = new DiffParser().parse(patch);

        assertEquals(2, lines.size());
        assertEquals(2, lines.get(0).startLine());
        assertEquals(2, lines.get(0).endLine());
        assertEquals(4, lines.get(1).startLine());
        assertTrue(lines.stream().allMatch(line -> line.filePath().equals("src/A.java")));
    }

    @Test
    void parsesDeletionOnlyHunkAsHeadLineGap() {
        String patch = """
                diff --git a/src/A.java b/src/A.java
                --- a/src/A.java
                +++ b/src/A.java
                @@ -1,6 +1,5 @@
                 class A {
                     void run(int x) {
                -        if (x < 0) return;
                         work(x);
                     }
                 }
                """;

        List<ChangedLine> lines = new DiffParser().parse(patch);

        assertEquals(1, lines.size());
        ChangedLine deletion = lines.get(0);
        assertEquals("src/A.java", deletion.filePath());
        assertEquals(2, deletion.startLine());
        assertEquals(3, deletion.endLine());
        assertTrue(deletion.isDeletion());
    }

    @Test
    void parsesMixedHunkWithSeparateDeletionAndAdditionWithoutMerging() {
        String patch = """
                diff --git a/src/A.java b/src/A.java
                --- a/src/A.java
                +++ b/src/A.java
                @@ -1,8 +1,8 @@
                 class A {
                     void first() {
                -        removed();
                     }
                     void second() {
                +        added();
                     }
                 }
                """;

        List<ChangedLine> lines = new DiffParser().parse(patch);

        assertEquals(2, lines.size());
        assertEquals(new ChangedLine("src/A.java", 2, 3, ChangedLine.Kind.DELETION), lines.get(0));
        assertEquals(new ChangedLine("src/A.java", 5, 5, ChangedLine.Kind.ADDITION), lines.get(1));
    }

    @Test
    void parsesDefects4jDeletionOnlyReferencePatches() throws Exception {
        DiffParser parser = new DiffParser();

        String patch14 = readResource("/defects4j/Time/patches/14.src.patch");
        List<ChangedLine> lines14 = parser.parse(patch14);
        assertEquals(2, lines14.size());
        assertEquals(
                new ChangedLine("src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java", 208, 209, ChangedLine.Kind.DELETION),
                lines14.get(0));
        assertEquals(
                new ChangedLine("src/main/java/org/joda/time/chrono/BasicMonthOfYearDateTimeField.java", 209, 210, ChangedLine.Kind.DELETION),
                lines14.get(1));

        String patch15 = readResource("/defects4j/Time/patches/15.src.patch");
        List<ChangedLine> lines15 = parser.parse(patch15);
        assertEquals(1, lines15.size());
        assertEquals(
                new ChangedLine("src/main/java/org/joda/time/field/FieldUtils.java", 137, 138, ChangedLine.Kind.DELETION),
                lines15.get(0));

        String patch24 = readResource("/defects4j/Time/patches/24.src.patch");
        List<ChangedLine> lines24 = parser.parse(patch24);
        assertEquals(1, lines24.size());
        assertEquals(
                new ChangedLine("src/main/java/org/joda/time/format/DateTimeParserBucket.java", 354, 355, ChangedLine.Kind.DELETION),
                lines24.get(0));
    }

    private String readResource(String resourcePath) throws IOException {
        try (InputStream stream = DiffParserTest.class.getResourceAsStream(resourcePath)) {
            assertNotNull(stream, "Fixture ausente no classpath: " + resourcePath);
            return new String(stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
