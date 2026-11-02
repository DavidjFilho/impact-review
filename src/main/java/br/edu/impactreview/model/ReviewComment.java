package br.edu.impactreview.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record ReviewComment(
        String severity,
        String category,
        String file,
        Integer line,
        String message,
        String reasoning,
        String suggestion,
        @JsonProperty("related_method") String relatedMethod
) {
}
