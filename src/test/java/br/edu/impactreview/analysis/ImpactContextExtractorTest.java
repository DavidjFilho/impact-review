package br.edu.impactreview.analysis;

import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.MethodId;
import br.edu.impactreview.model.ResolutionKind;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ImpactContextExtractorTest {
    @Test
    void rendersCallerSourceWithoutTheRestOfTheFile() {
        MethodId fee = new MethodId("com.example.ShippingService", "calculateFee", List.of("double", "double"));
        MethodId total = new MethodId(
                "com.example.CheckoutService",
                "calculateOrderTotal",
                List.of("double", "double", "double"));
        CallGraph graph = new CallGraph();
        graph.addCall(total, fee, ResolutionKind.RESOLVED);

        ChangedMethod changed = new ChangedMethod(fee, "ShippingService.java", 3, 6, "calculateFee", "return reais;");
        ImpactedMethod impacted = new ImpactedMethod(
                total,
                "src/main/java/com/example/CheckoutService.java",
                "double calculateOrderTotal(double itemsPrice, double weight, double distance)",
                "double shipping = shippingService.calculateFee(weight, distance);\nreturn itemsPrice + shipping;",
                1,
                fee);

        String context = new ImpactContextExtractor().extract(List.of(changed), List.of(impacted), graph);

        assertTrue(context.contains("STRUCTURAL IMPACT CONTEXT"));
        assertTrue(context.contains("com.example.ShippingService#calculateFee(double,double)"));
        assertTrue(context.contains("com.example.CheckoutService#calculateOrderTotal(double,double,double)"));
        assertTrue(context.contains("CheckoutService.calculateOrderTotal()"));
        assertTrue(context.contains("CALLS"));
        assertTrue(context.contains("ShippingService.calculateFee()"));
        assertTrue(context.contains("itemsPrice + shipping"));
        assertFalse(context.contains("SECRET_FIELD_OUTSIDE_METHOD"));
    }
}
