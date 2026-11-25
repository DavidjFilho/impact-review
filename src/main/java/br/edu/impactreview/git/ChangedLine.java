package br.edu.impactreview.git;

import java.util.Objects;

public record ChangedLine(String filePath, int startLine, int endLine, Kind kind) {
    public enum Kind {
        ADDITION,
        DELETION
    }

    public ChangedLine {
        Objects.requireNonNull(kind, "kind is required");
    }

    public ChangedLine(String filePath, int startLine, int endLine) {
        this(filePath, startLine, endLine, Kind.ADDITION);
    }

    public boolean isDeletion() {
        return kind == Kind.DELETION;
    }
}
