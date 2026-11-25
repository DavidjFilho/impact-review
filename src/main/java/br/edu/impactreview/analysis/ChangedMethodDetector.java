package br.edu.impactreview.analysis;

import br.edu.impactreview.git.ChangedLine;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.MethodId;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

public final class ChangedMethodDetector {
    private static final Logger log = LoggerFactory.getLogger(ChangedMethodDetector.class);

    public List<ChangedMethod> detect(
            List<ChangedLine> changedLines,
            Function<String, String> headSources,
            JavaParser parser
    ) {
        Map<MethodId, ChangedMethod> found = new LinkedHashMap<>();
        for (ChangedLine changedLine : changedLines) {
            String content = headSources.apply(changedLine.filePath());
            if (content == null) {
                log.warn("Could not read HEAD version of {}", changedLine.filePath());
                continue;
            }
            ParseResult<CompilationUnit> parsed = parser.parse(content);
            if (parsed.getResult().isEmpty()) {
                log.warn("Invalid Java file {}: {}", changedLine.filePath(), parsed.getProblems());
                continue;
            }
            if (!parsed.isSuccessful()) {
                log.warn("Java file parsed with problems {}: {}", changedLine.filePath(), parsed.getProblems());
            }
            CompilationUnit unit = parsed.getResult().get();
            List<CallableDeclaration<?>> matches = intersecting(unit, changedLine);
            if (matches.isEmpty()) {
                log.warn(
                        "No method mapped for {}:{}-{}",
                        changedLine.filePath(),
                        changedLine.startLine(),
                        changedLine.endLine());
                continue;
            }
            for (CallableDeclaration<?> declaration : innermost(matches)) {
                if (declaration.getRange().isEmpty()) {
                    log.warn("Method without range in {}", changedLine.filePath());
                    continue;
                }
                var range = declaration.getRange().get();
                MethodId id = MethodIdentifiers.from(declaration);
                ChangedMethod changedMethod = new ChangedMethod(
                        id,
                        changedLine.filePath(),
                        range.begin.line,
                        range.end.line,
                        MethodIdentifiers.signature(declaration),
                        declaration.toString());
                if (found.putIfAbsent(id, changedMethod) == null) {
                    log.info("Changed method: {}", id.stableId());
                }
            }
        }
        return List.copyOf(found.values());
    }

    private List<CallableDeclaration<?>> intersecting(CompilationUnit unit, ChangedLine changedLine) {
        List<CallableDeclaration<?>> matches = new ArrayList<>();
        for (MethodDeclaration method : unit.findAll(MethodDeclaration.class)) {
            if (intersects(method, changedLine)) {
                matches.add(method);
            }
        }
        for (ConstructorDeclaration constructor : unit.findAll(ConstructorDeclaration.class)) {
            if (intersects(constructor, changedLine)) {
                matches.add(constructor);
            }
        }
        return matches;
    }

    private boolean intersects(CallableDeclaration<?> declaration, ChangedLine changedLine) {
        return declaration.getRange()
                .map(range -> {
                    if (changedLine.isDeletion()) {
                        return changedLine.startLine() >= range.begin.line && changedLine.endLine() <= range.end.line;
                    }
                    return range.begin.line <= changedLine.endLine() && changedLine.startLine() <= range.end.line;
                })
                .orElse(false);
    }

    private List<CallableDeclaration<?>> innermost(List<CallableDeclaration<?>> matches) {
        List<CallableDeclaration<?>> selected = new ArrayList<>();
        for (CallableDeclaration<?> candidate : matches) {
            boolean containsAnother = matches.stream()
                    .anyMatch(other -> other != candidate && contains(candidate, other));
            if (!containsAnother) {
                selected.add(candidate);
            }
        }
        return selected;
    }

    private boolean contains(CallableDeclaration<?> outer, CallableDeclaration<?> inner) {
        if (outer.getRange().isEmpty() || inner.getRange().isEmpty()) {
            return false;
        }
        var outerRange = outer.getRange().get();
        var innerRange = inner.getRange().get();
        boolean wraps = outerRange.begin.line <= innerRange.begin.line && outerRange.end.line >= innerRange.end.line;
        boolean same = outerRange.begin.line == innerRange.begin.line && outerRange.end.line == innerRange.end.line;
        return wraps && !same;
    }
}
