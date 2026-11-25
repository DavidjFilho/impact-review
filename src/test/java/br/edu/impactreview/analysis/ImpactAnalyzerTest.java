package br.edu.impactreview.analysis;

import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.MethodInfo;
import br.edu.impactreview.model.ResolutionKind;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ImpactAnalyzerTest {
    private final MethodId fee = new MethodId("com.example.ShippingService", "calculateFee", List.of("double", "double"));
    private final MethodId total = new MethodId(
            "com.example.CheckoutService",
            "calculateOrderTotal",
            List.of("double", "double", "double"));

    @Test
    void directCallerOfChangedMethodIsImpacted() {
        CallGraph graph = new CallGraph();
        graph.addCall(total, fee, ResolutionKind.RESOLVED);
        MethodIndex index = indexOf(fee, total);

        List<ImpactedMethod> impacted = new ImpactAnalyzer().analyze(
                List.of(changed(fee)),
                graph,
                index,
                1);

        assertEquals(1, impacted.size());
        assertEquals(total, impacted.get(0).id());
        assertEquals(fee, impacted.get(0).impactedBy());
        assertEquals(1, impacted.get(0).depth());
        assertTrue(impacted.get(0).sourceCode().contains("calculateFee"));
    }

    @Test
    void changedCallerIsNotRepeatedInTheImpactContext() {
        CallGraph graph = new CallGraph();
        graph.addCall(total, fee, ResolutionKind.RESOLVED);
        MethodIndex index = indexOf(fee, total);

        List<ImpactedMethod> impacted = new ImpactAnalyzer().analyze(
                List.of(changed(fee), changed(total)),
                graph,
                index,
                1);

        assertTrue(impacted.isEmpty());
    }

    @Test
    void depthTwoIncludesCallersOfCallers() {
        MethodId main = new MethodId("com.example.Main", "main", List.of("java.lang.String[]"));
        CallGraph graph = new CallGraph();
        graph.addCall(total, fee, ResolutionKind.RESOLVED);
        graph.addCall(main, total, ResolutionKind.RESOLVED);
        MethodIndex index = indexOf(fee, total, main);

        List<ImpactedMethod> depthOne = new ImpactAnalyzer().analyze(List.of(changed(fee)), graph, index, 1);
        List<ImpactedMethod> depthTwo = new ImpactAnalyzer().analyze(List.of(changed(fee)), graph, index, 2);

        assertEquals(List.of(total), depthOne.stream().map(ImpactedMethod::id).toList());
        assertEquals(List.of(total, main), depthTwo.stream().map(ImpactedMethod::id).toList());
        assertEquals(2, depthTwo.get(1).depth());
    }

    @Test
    void cyclesAreVisitedOnce() {
        CallGraph graph = new CallGraph();
        graph.addCall(total, fee, ResolutionKind.RESOLVED);
        graph.addCall(fee, total, ResolutionKind.RESOLVED);

        List<ImpactedMethod> impacted = new ImpactAnalyzer().analyze(
                List.of(changed(fee)),
                graph,
                indexOf(fee, total),
                4);

        assertEquals(1, impacted.size());
        assertEquals(total, impacted.get(0).id());
    }

    @Test
    void stopsAtTheConfiguredLimit() {
        CallGraph graph = new CallGraph();
        MethodIndex index = new MethodIndex();
        index.add(info(fee));
        List<MethodId> callers = new ArrayList<>();
        for (int number = 0; number < 12; number++) {
            MethodId caller = new MethodId("com.example.Caller" + number, "run", List.of());
            callers.add(caller);
            index.add(info(caller));
            graph.addCall(caller, fee, ResolutionKind.RESOLVED);
        }

        List<ImpactedMethod> impacted = new ImpactAnalyzer().analyze(List.of(changed(fee)), graph, index, 1, 10);

        assertEquals(10, impacted.size());
    }

    private MethodIndex indexOf(MethodId... ids) {
        MethodIndex index = new MethodIndex();
        for (MethodId id : ids) {
            index.add(info(id));
        }
        return index;
    }

    private MethodInfo info(MethodId id) {
        return new MethodInfo(
                id,
                "src/" + id.methodName() + ".java",
                1,
                5,
                id.methodName(),
                "double shipping = shippingService.calculateFee(weight, distance);");
    }

    private ChangedMethod changed(MethodId id) {
        return new ChangedMethod(id, "src/" + id.methodName() + ".java", 1, 4, id.methodName(), "changed");
    }
}
