package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import com.github.javaparser.ast.body.CallableDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MethodIdentifiersTest {
    @Test
    void astAndSymbolSolverProduceIdenticalIdsAcrossJavaTypeForms(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("Target.java"), """
                package demo;

                import java.util.List;
                import java.util.Map;

                public class Target<T extends Number> {
                    public static class Inner {}

                    public Target(int size) {}
                    public Target(String label) {}

                    public void primitives(int a, double b, boolean c) {}
                    public void qualified(java.util.Set<String> items, List<Integer> list, Map.Entry<String, Integer> entry) {}
                    public void arraysAndVarargs(int[][] matrix, String... labels) {}
                    public void varargsOfArray(int[]... rows) {}
                    public void genericParam(T value) {}
                    public <U> void unboundedGeneric(U value) {}
                    public void innerParam(Inner inner) {}
                }
                """);
        Files.writeString(source.resolve("Caller.java"), """
                package demo;

                import java.util.List;
                import java.util.Map;
                import java.util.Set;

                public class Caller {
                    public void invokeAll(
                            Target<Integer> target,
                            Set<String> set,
                            List<Integer> list,
                            Map.Entry<String, Integer> entry,
                            Target.Inner inner
                    ) {
                        target.primitives(1, 2.0, true);
                        target.qualified(set, list, entry);
                        target.arraysAndVarargs(new int[1][1], "a", "b");
                        target.varargsOfArray(new int[1][1]);
                        target.genericParam(42);
                        target.unboundedGeneric("x");
                        target.innerParam(inner);
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        MethodIndex index = model.methodIndex();

        assertTrue(index.get(new MethodId("demo.Target", "Target", List.of("int"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "Target", List.of("java.lang.String"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "primitives", List.of("int", "double", "boolean"))).isPresent());
        assertTrue(index.get(new MethodId(
                "demo.Target",
                "qualified",
                List.of("java.util.Set", "java.util.List", "java.util.Map.Entry"))).isPresent());
        assertTrue(index.get(new MethodId(
                "demo.Target",
                "arraysAndVarargs",
                List.of("int[][]", "java.lang.String[]"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "varargsOfArray", List.of("int[][]"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "genericParam", List.of("java.lang.Number"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "unboundedGeneric", List.of("java.lang.Object"))).isPresent());
        assertTrue(index.get(new MethodId("demo.Target", "innerParam", List.of("demo.Target.Inner"))).isPresent());

        Map<String, MethodId> astIdsByName = model.compilationUnits().stream()
                .flatMap(unit -> unit.findAll(MethodDeclaration.class).stream())
                .filter(method -> method.findAncestor(com.github.javaparser.ast.body.ClassOrInterfaceDeclaration.class)
                        .map(cls -> cls.getNameAsString().equals("Target"))
                        .orElse(false))
                .collect(Collectors.toMap(CallableDeclaration::getNameAsString, MethodIdentifiers::from));

        List<MethodCallExpr> calls = model.compilationUnits().stream()
                .flatMap(unit -> unit.findAll(MethodCallExpr.class).stream())
                .toList();
        assertEquals(7, calls.size());

        for (MethodCallExpr call : calls) {
            ResolvedMethodDeclaration resolved = call.resolve();
            MethodId fromResolved = MethodIdentifiers.fromResolved(resolved);
            MethodId fromAst = astIdsByName.get(call.getNameAsString());
            assertEquals(fromAst, fromResolved, "Mismatch for call " + call);
        }

        CallGraph graph = new CallGraphBuilder().build(model);
        MethodId invokeAll = new MethodId(
                "demo.Caller",
                "invokeAll",
                List.of("demo.Target", "java.util.Set", "java.util.List", "java.util.Map.Entry", "demo.Target.Inner"));
        assertEquals(7, graph.calleesOf(invokeAll).size(), graph.edges().toString());
    }

    @Test
    void separatesAnonymousClassMethodsFromEnclosingClassMethods(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("Host.java"), """
                package demo;

                public class Host {
                    private final Runnable task = new Runnable() {
                        @Override
                        public void run() {
                            System.out.println("anon");
                        }
                    };

                    public void run() {
                        task.run();
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        MethodId hostRun = new MethodId("demo.Host", "run", List.of());
        MethodId anonRun = new MethodId("demo.Host.Anonymous1", "run", List.of());

        assertNotEquals(hostRun, anonRun);
        assertTrue(model.methodIndex().get(hostRun).isPresent());
        assertTrue(model.methodIndex().get(anonRun).isPresent());
        assertTrue(model.methodIndex().get(hostRun).get().sourceCode().contains("task.run()"));
        assertTrue(model.methodIndex().get(anonRun).get().sourceCode().contains("anon"));
    }

    @Test
    void fallsBackGracefullyWhenParameterTypesCannotBeResolved(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("UnresolvedParams.java"), """
                package demo;

                import external.lib.Alpha;
                import external.lib.Beta;

                public class UnresolvedParams {
                    public void handle(Alpha value) {}
                    public void handle(Beta value) {}
                    public void handle(UnknownLocal... values) {}
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        MethodId alpha = new MethodId("demo.UnresolvedParams", "handle", List.of("external.lib.Alpha"));
        MethodId beta = new MethodId("demo.UnresolvedParams", "handle", List.of("external.lib.Beta"));
        MethodId unknownVarargs = new MethodId("demo.UnresolvedParams", "handle", List.of("demo.UnknownLocal[]"));

        assertTrue(model.methodIndex().get(alpha).isPresent(), model.methodIndex().all().toString());
        assertTrue(model.methodIndex().get(beta).isPresent(), model.methodIndex().all().toString());
        assertTrue(model.methodIndex().get(unknownVarargs).isPresent(), model.methodIndex().all().toString());
    }
}
