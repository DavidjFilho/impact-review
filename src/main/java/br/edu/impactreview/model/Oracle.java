package br.edu.impactreview.model;

/**
 * Estrutura reservada para a fase futura de avaliação pointwise.
 * O MVP não usa esta classe e não chama um juiz.
 */
public class Oracle {
    private final String bugDescription;
    private final String changedMethod;
    private final String impactedMethod;
    private final String expectedBehavior;

    public Oracle(String bugDescription, String changedMethod, String impactedMethod, String expectedBehavior) {
        this.bugDescription = bugDescription;
        this.changedMethod = changedMethod;
        this.impactedMethod = impactedMethod;
        this.expectedBehavior = expectedBehavior;
    }

    public String getBugDescription() {
        return bugDescription;
    }

    public String getChangedMethod() {
        return changedMethod;
    }

    public String getImpactedMethod() {
        return impactedMethod;
    }

    public String getExpectedBehavior() {
        return expectedBehavior;
    }
}
