package br.edu.impactreview.analysis;

import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ResolutionKind;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CallGraphBuilderTest {
    @Test
    void checkoutServiceCallsShippingFee() {
        Path sample = Path.of("samples", "ecommerce-template");
        ProjectModel model = new JavaProjectAnalyzer().analyze(sample);
        CallGraph graph = new CallGraphBuilder().build(model);

        MethodId fee = new MethodId("com.example.ShippingService", "calculateFee", 2);
        MethodId total = new MethodId("com.example.CheckoutService", "calculateOrderTotal", 3);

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
        MethodId caller = new MethodId("demo.Caller", "start", 0);
        MethodId worker = new MethodId("demo.Worker", "run", 0);

        assertTrue(graph.callersOf(worker).contains(caller), graph.edges().toString());
        assertEquals(ResolutionKind.HEURISTIC, graph.edges().get(0).resolution());
    }
}

