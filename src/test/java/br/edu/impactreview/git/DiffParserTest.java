package br.edu.impactreview.git;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DiffParserTest {
    @Test
    void parsesAddedLinesAndIgnoresNonJavaAndDeletions() {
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
}
