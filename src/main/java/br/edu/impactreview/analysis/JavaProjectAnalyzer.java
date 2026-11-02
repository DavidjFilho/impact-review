package br.edu.impactreview.analysis;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.MethodInfo;
import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.ConstructorDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.symbolsolver.JavaSymbolSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.CombinedTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.JavaParserTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.ReflectionTypeSolver;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

public final class JavaProjectAnalyzer {
    private static final Logger log = LoggerFactory.getLogger(JavaProjectAnalyzer.class);

    public ProjectModel analyze(Path projectRoot) {
        List<Path> sourceRoots = findSourceRoots(projectRoot);
        if (sourceRoots.isEmpty()) {
            throw new FatalReviewException("Nenhum diretório src/main/java encontrado em " + projectRoot);
        }
        CombinedTypeSolver typeSolver = new CombinedTypeSolver();
        for (Path sourceRoot : sourceRoots) {
            try {
                typeSolver.add(new JavaParserTypeSolver(sourceRoot.toFile()));
            } catch (RuntimeException exception) {
                log.warn("Could not create type solver for {}: {}", sourceRoot, exception.getMessage());
            }
        }
        typeSolver.add(new ReflectionTypeSolver());

        ParserConfiguration configuration = new ParserConfiguration();
        configuration.setLanguageLevel(ParserConfiguration.LanguageLevel.JAVA_17);
        configuration.setSymbolResolver(new JavaSymbolSolver(typeSolver));
        JavaParser parser = new JavaParser(configuration);

        MethodIndex index = new MethodIndex();
        List<CompilationUnit> units = new ArrayList<>();
        for (Path file : javaFiles(sourceRoots)) {
            parseFile(projectRoot, parser, index, units, file);
        }
        return new ProjectModel(projectRoot, List.copyOf(sourceRoots), List.copyOf(units), index, parser);
    }

    private void parseFile(
            Path projectRoot,
            JavaParser parser,
            MethodIndex index,
            List<CompilationUnit> units,
            Path file
    ) {
        ParseResult<CompilationUnit> result;
        try {
            result = parser.parse(file);
        } catch (IOException exception) {
            log.warn("Could not read Java file {}: {}", file, exception.getMessage());
            return;
        }
        if (result.getResult().isEmpty()) {
            log.warn("Invalid Java file {}: {}", file, result.getProblems());
            return;
        }
        if (!result.isSuccessful()) {
            log.warn("Java file parsed with problems {}: {}", file, result.getProblems());
        }
        CompilationUnit unit = result.getResult().get();
        unit.setStorage(file);
        units.add(unit);
        indexDeclarations(index, unit, relative(projectRoot, file));
    }

    private void indexDeclarations(MethodIndex index, CompilationUnit unit, String relativePath) {
        List<CallableDeclaration<?>> declarations = new ArrayList<>();
        declarations.addAll(unit.findAll(MethodDeclaration.class));
        declarations.addAll(unit.findAll(ConstructorDeclaration.class));
        for (CallableDeclaration<?> declaration : declarations) {
            if (declaration.getRange().isEmpty()) {
                log.warn("Method without range in {}", relativePath);
                continue;
            }
            var range = declaration.getRange().get();
            MethodId id = MethodIdentifiers.from(declaration);
            MethodInfo info = new MethodInfo(
                    id,
                    relativePath,
                    range.begin.line,
                    range.end.line,
                    MethodIdentifiers.signature(declaration),
                    declaration.toString());
            if (!index.add(info)) {
                log.warn("Duplicate method id {} in {}", id, relativePath);
            }
        }
    }

    private List<Path> findSourceRoots(Path projectRoot) {
        if (!Files.isDirectory(projectRoot)) {
            throw new FatalReviewException("Repositório inexistente: " + projectRoot);
        }
        try (Stream<Path> walk = Files.walk(projectRoot)) {
            return walk.filter(Files::isDirectory)
                    .filter(path -> !ignored(path))
                    .filter(this::isMainJava)
                    .sorted()
                    .toList();
        } catch (IOException exception) {
            throw new FatalReviewException("Falha ao ler o projeto: " + exception.getMessage());
        }
    }

    private List<Path> javaFiles(List<Path> sourceRoots) {
        List<Path> files = new ArrayList<>();
        for (Path sourceRoot : sourceRoots) {
            try (Stream<Path> walk = Files.walk(sourceRoot)) {
                walk.filter(Files::isRegularFile)
                        .filter(path -> path.getFileName().toString().endsWith(".java"))
                        .forEach(files::add);
            } catch (IOException exception) {
                log.warn("Could not walk source root {}: {}", sourceRoot, exception.getMessage());
            }
        }
        files.sort(Comparator.comparing(path -> path.toString().replace('\\', '/')));
        return files;
    }

    private boolean isMainJava(Path path) {
        if (!"java".equals(name(path))) {
            return false;
        }
        Path main = path.getParent();
        Path src = main == null ? null : main.getParent();
        return "main".equals(name(main)) && "src".equals(name(src));
    }

    private boolean ignored(Path path) {
        for (Path part : path) {
            String name = part.toString();
            if (name.equals("target") || name.equals(".git") || name.equals("output") || name.equals(".idea")) {
                return true;
            }
        }
        return false;
    }

    private String name(Path path) {
        if (path == null || path.getFileName() == null) {
            return "";
        }
        return path.getFileName().toString();
    }

    private String relative(Path root, Path file) {
        try {
            return root.relativize(file.toAbsolutePath().normalize()).toString().replace('\\', '/');
        } catch (IllegalArgumentException exception) {
            return file.toString().replace('\\', '/');
        }
    }
}
