package br.edu.impactreview.analysis;

import com.github.javaparser.JavaParser;
import com.github.javaparser.ast.CompilationUnit;

import java.nio.file.Path;
import java.util.List;

public record ProjectModel(
        Path projectRoot,
        List<Path> sourceRoots,
        List<CompilationUnit> compilationUnits,
        MethodIndex methodIndex,
        JavaParser parser
) {
}
