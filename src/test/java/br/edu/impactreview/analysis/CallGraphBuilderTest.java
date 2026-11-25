package br.edu.impactreview.analysis;

import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ResolutionKind;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CallGraphBuilderTest {
    @Test
    void checkoutServiceCallsShippingFee() {
        Path sample = Path.of("samples", "ecommerce-template");
        ProjectModel model = new JavaProjectAnalyzer().analyze(sample);
        CallGraph graph = new CallGraphBuilder().build(model);

        MethodId fee = new MethodId("com.example.ShippingService", "calculateFee", List.of("double", "double"));
        MethodId total = new MethodId(
                "com.example.CheckoutService",
                "calculateOrderTotal",
                List.of("double", "double", "double"));

        assertTrue(model.methodIndex().get(fee).isPresent(), model.methodIndex().all().toString());
        assertTrue(model.methodIndex().get(total).isPresent(), model.methodIndex().all().toString());
        assertTrue(graph.callersOf(fee).contains(total), graph.edges().toString());
    }

    @Test
    void fallsBackToAUniqueNameAndArityWhenResolutionFails(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("Caller.java"), """
                package demo;

                public class Caller {
                    public void start() {
                        helper.run();
                    }
                }
                """);
        Files.writeString(source.resolve("Worker.java"), """
                package demo;

                public class Worker {
                    public void run() {
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        CallGraph graph = new CallGraphBuilder().build(model);
        MethodId caller = new MethodId("demo.Caller", "start", List.of());
        MethodId worker = new MethodId("demo.Worker", "run", List.of());

        assertTrue(graph.callersOf(worker).contains(caller), graph.edges().toString());
        assertEquals(ResolutionKind.HEURISTIC, graph.edges().get(0).resolution());
    }

    @Test
    void distinguishesOverloadsWithSameArityAndIsolatesImpact(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("InstantType.java"), """
                package demo;
                public interface InstantType {}
                """);
        Files.writeString(source.resolve("PartialType.java"), """
                package demo;
                public interface PartialType {}
                """);
        Files.writeString(source.resolve("FieldType.java"), """
                package demo;
                public class FieldType {}
                """);
        Files.writeString(source.resolve("PeriodType.java"), """
                package demo;
                public class PeriodType {}
                """);
        Files.writeString(source.resolve("Calculator.java"), """
                package demo;

                public class Calculator {
                    public static int between(InstantType start, InstantType end, FieldType field) {
                        return 1;
                    }

                    public static int between(PartialType start, PartialType end, PeriodType zero) {
                        return 2;
                    }
                }
                """);
        Files.writeString(source.resolve("Callers.java"), """
                package demo;

                public class Callers {
                    public int callInstant(InstantType a, InstantType b, FieldType f) {
                        return Calculator.between(a, b, f);
                    }

                    public int callPartial(PartialType a, PartialType b, PeriodType z) {
                        return Calculator.between(a, b, z);
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        CallGraph graph = new CallGraphBuilder().build(model);

        MethodId instantBetween = new MethodId(
                "demo.Calculator",
                "between",
                List.of("demo.InstantType", "demo.InstantType", "demo.FieldType"));
        MethodId partialBetween = new MethodId(
                "demo.Calculator",
                "between",
                List.of("demo.PartialType", "demo.PartialType", "demo.PeriodType"));
        MethodId callInstant = new MethodId(
                "demo.Callers",
                "callInstant",
                List.of("demo.InstantType", "demo.InstantType", "demo.FieldType"));
        MethodId callPartial = new MethodId(
                "demo.Callers",
                "callPartial",
                List.of("demo.PartialType", "demo.PartialType", "demo.PeriodType"));

        assertTrue(model.methodIndex().get(instantBetween).isPresent());
        assertTrue(model.methodIndex().get(partialBetween).isPresent());
        assertTrue(model.methodIndex().get(instantBetween).get().sourceCode().contains("return 1;"));
        assertTrue(model.methodIndex().get(partialBetween).get().sourceCode().contains("return 2;"));

        assertTrue(graph.callersOf(instantBetween).contains(callInstant));
        assertFalse(graph.callersOf(instantBetween).contains(callPartial));
        assertTrue(graph.callersOf(partialBetween).contains(callPartial));
        assertFalse(graph.callersOf(partialBetween).contains(callInstant));

        ChangedMethod modifiedOverload = new ChangedMethod(
                partialBetween,
                "src/main/java/demo/Calculator.java",
                8,
                10,
                "public static int between(PartialType start, PartialType end, PeriodType zero)",
                "return 2;");
        List<ImpactedMethod> impacted = new ImpactAnalyzer().analyze(
                List.of(modifiedOverload),
                graph,
                model.methodIndex(),
                1);

        assertEquals(1, impacted.size());
        assertEquals(callPartial, impacted.get(0).id());
        assertEquals(partialBetween, impacted.get(0).impactedBy());
        assertTrue(impacted.get(0).sourceCode().contains("callPartial"));
    }

    @Test
    void doesNotCreateArbitraryEdgeForAmbiguousUnresolvedOverloadedCall(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("Service.java"), """
                package demo;

                public class Service {
                    public void process(int value) {}
                    public void process(String value) {}
                }
                """);
        Files.writeString(source.resolve("Caller.java"), """
                package demo;

                public class Caller {
                    public void invoke() {
                        unknownTarget.process(unknownArg);
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        CallGraph graph = new CallGraphBuilder().build(model);

        MethodId caller = new MethodId("demo.Caller", "invoke", List.of());
        assertTrue(graph.calleesOf(caller).isEmpty(), graph.edges().toString());
        assertEquals(0, graph.edgeCount());
    }

    @Test
    void doesNotHeuristicallyLinkExternalJdkCallToProjectMethod(@TempDir Path temp) throws Exception {
        Path source = temp.resolve("src/main/java/demo");
        Files.createDirectories(source);
        Files.writeString(source.resolve("LocalClock.java"), """
                package demo;

                public class LocalClock {
                    public void setTime(long millis) {}
                }
                """);
        Files.writeString(source.resolve("CalendarUser.java"), """
                package demo;

                import java.util.Calendar;
                import java.util.Date;

                public class CalendarUser {
                    public void reset(Calendar calendar, Date date) {
                        calendar.setTime(date);
                    }
                }
                """);

        ProjectModel model = new JavaProjectAnalyzer().analyze(temp);
        CallGraph graph = new CallGraphBuilder().build(model);

        MethodId reset = new MethodId(
                "demo.CalendarUser",
                "reset",
                List.of("java.util.Calendar", "java.util.Date"));
        assertTrue(graph.calleesOf(reset).isEmpty(), graph.edges().toString());
    }
}
