package br.edu.impactreview.model;

public record CallEdge(MethodId caller, MethodId callee, ResolutionKind resolution) {
}
