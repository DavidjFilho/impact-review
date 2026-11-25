package br.edu.impactreview.git;

import java.util.ArrayList;
import java.util.List;

public final class DiffParser {
    public List<ChangedLine> parse(String patch) {
        if (patch == null || patch.isBlank()) {
            return List.of();
        }
        List<ChangedLine> collected = new ArrayList<>();
        String currentFile = null;
        boolean include = false;
        boolean inHunk = false;
        int newLine = 1;
        int[] additionRange = {-1, -1};
        boolean pendingDeletion = false;

        for (String raw : patch.split("\\R", -1)) {
            if (raw.startsWith("diff --git ")) {
                pendingDeletion = flush(collected, currentFile, include, additionRange, pendingDeletion, newLine);
                currentFile = null;
                include = false;
                inHunk = false;
                continue;
            }
            if (raw.startsWith("+++ ")) {
                String path = normalizePath(raw.substring(4).trim());
                if ("/dev/null".equals(path) || !path.endsWith(".java")) {
                    include = false;
                    currentFile = null;
                } else {
                    include = true;
                    currentFile = path;
                }
                continue;
            }
            if (isMetadata(raw)) {
                continue;
            }
            if (raw.startsWith("@@")) {
                pendingDeletion = flush(collected, currentFile, include, additionRange, pendingDeletion, newLine);
                inHunk = include;
                newLine = newStart(raw);
                continue;
            }
            if (!include || !inHunk || currentFile == null) {
                continue;
            }
            if (raw.startsWith("\\")) {
                continue;
            }
            if (raw.startsWith("+")) {
                pendingDeletion = false;
                if (additionRange[0] < 0) {
                    additionRange[0] = newLine;
                }
                additionRange[1] = newLine;
                newLine++;
                continue;
            }
            if (raw.startsWith("-")) {
                if (additionRange[0] < 0) {
                    pendingDeletion = true;
                }
                continue;
            }
            if (raw.startsWith(" ")) {
                pendingDeletion = flush(collected, currentFile, include, additionRange, pendingDeletion, newLine);
                newLine++;
            }
        }
        flush(collected, currentFile, include, additionRange, pendingDeletion, newLine);
        return merge(collected);
    }

    private boolean isMetadata(String raw) {
        return raw.startsWith("--- ")
                || raw.startsWith("index ")
                || raw.startsWith("new file")
                || raw.startsWith("deleted file")
                || raw.startsWith("similarity ")
                || raw.startsWith("rename ")
                || raw.startsWith("old mode")
                || raw.startsWith("new mode")
                || raw.startsWith("copy ")
                || raw.startsWith("dissimilarity ");
    }

    private int newStart(String hunkHeader) {
        int plus = hunkHeader.indexOf('+');
        if (plus < 0) {
            return 1;
        }
        int end = plus + 1;
        while (end < hunkHeader.length()) {
            char current = hunkHeader.charAt(end);
            if (!Character.isDigit(current) && current != ',') {
                break;
            }
            end++;
        }
        String spec = hunkHeader.substring(plus + 1, end);
        int comma = spec.indexOf(',');
        String start = comma >= 0 ? spec.substring(0, comma) : spec;
        if (start.isEmpty()) {
            return 1;
        }
        return Integer.parseInt(start);
    }

    private String normalizePath(String path) {
        String value = path;
        if (value.length() >= 2 && value.startsWith("\"") && value.endsWith("\"")) {
            value = value.substring(1, value.length() - 1);
        }
        int tab = value.indexOf('\t');
        if (tab >= 0) {
            value = value.substring(0, tab);
        }
        if (value.startsWith("b/")) {
            value = value.substring(2);
        }
        return value.replace('\\', '/');
    }

    private boolean flush(
            List<ChangedLine> collected,
            String file,
            boolean include,
            int[] additionRange,
            boolean pendingDeletion,
            int newLine
    ) {
        if (include && file != null) {
            if (additionRange[0] > 0 && additionRange[1] >= additionRange[0]) {
                collected.add(new ChangedLine(file, additionRange[0], additionRange[1], ChangedLine.Kind.ADDITION));
            } else if (pendingDeletion) {
                int beforeLine = Math.max(0, newLine - 1);
                int afterLine = Math.max(1, newLine);
                collected.add(new ChangedLine(file, beforeLine, afterLine, ChangedLine.Kind.DELETION));
            }
        }
        additionRange[0] = -1;
        additionRange[1] = -1;
        return false;
    }

    private List<ChangedLine> merge(List<ChangedLine> ranges) {
        if (ranges.isEmpty()) {
            return List.of();
        }
        List<ChangedLine> merged = new ArrayList<>();
        ChangedLine current = ranges.get(0);
        for (int index = 1; index < ranges.size(); index++) {
            ChangedLine next = ranges.get(index);
            boolean sameFileAndKind = current.filePath().equals(next.filePath()) && current.kind() == next.kind();
            if (sameFileAndKind && !current.isDeletion() && next.startLine() <= current.endLine() + 1) {
                current = new ChangedLine(
                        current.filePath(),
                        current.startLine(),
                        Math.max(current.endLine(), next.endLine()),
                        ChangedLine.Kind.ADDITION);
            } else if (sameFileAndKind
                    && current.isDeletion()
                    && current.startLine() == next.startLine()
                    && current.endLine() == next.endLine()) {
                continue;
            } else {
                merged.add(current);
                current = next;
            }
        }
        merged.add(current);
        return List.copyOf(merged);
    }
}
