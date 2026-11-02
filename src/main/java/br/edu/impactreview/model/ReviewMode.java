package br.edu.impactreview.model;

import br.edu.impactreview.FatalReviewException;

import java.util.Locale;

public enum ReviewMode {
    DIFF,
    CIA,
    BOTH;

    public static ReviewMode parse(String value) {
        if (value == null || value.isBlank()) {
            throw new FatalReviewException("Modo inválido. Use diff, cia ou both.");
        }
        return switch (value.toLowerCase(Locale.ROOT)) {
            case "diff" -> DIFF;
            case "cia" -> CIA;
            case "both" -> BOTH;
            default -> throw new FatalReviewException("Modo inválido: " + value + ". Use diff, cia ou both.");
        };
    }

    public boolean runC1() {
        return this == DIFF || this == BOTH;
    }

    public boolean runC2() {
        return this == CIA || this == BOTH;
    }
}
