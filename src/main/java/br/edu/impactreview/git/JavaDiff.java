package br.edu.impactreview.git;

public record JavaDiff(String patch, int javaFileCount, int skippedNonJava) {
}
