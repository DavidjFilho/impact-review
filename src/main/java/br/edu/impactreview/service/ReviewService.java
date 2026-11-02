package br.edu.impactreview.service;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.analysis.CallGraph;
import br.edu.impactreview.analysis.CallGraphBuilder;
import br.edu.impactreview.analysis.ChangedMethodDetector;
import br.edu.impactreview.analysis.ImpactAnalyzer;
import br.edu.impactreview.analysis.ImpactContextExtractor;
import br.edu.impactreview.analysis.JavaProjectAnalyzer;
import br.edu.impactreview.analysis.ProjectModel;
import br.edu.impactreview.git.ChangedLine;
import br.edu.impactreview.git.DiffExtractor;
import br.edu.impactreview.git.DiffParser;
import br.edu.impactreview.git.GitRepository;
import br.edu.impactreview.git.JavaDiff;
import br.edu.impactreview.llm.LlmClient;
import br.edu.impactreview.llm.OpenAiCompatibleLlmClient;
import br.edu.impactreview.model.ChangedMethod;
import br.edu.impactreview.model.ImpactedMethod;
import br.edu.impactreview.model.ReviewResult;
import br.edu.impactreview.output.ArtifactWriter;
import br.edu.impactreview.output.ReportWriter;
import br.edu.impactreview.prompt.ReviewPromptBuilder;
import org.eclipse.jgit.lib.ObjectId;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.file.Path;
import java.util.List;

public final class ReviewService {
    private static final Logger log = LoggerFactory.getLogger(ReviewService.class);

    public ReviewRun execute(ReviewRequest request) {
        validate(request);
        Path repo = request.repo().toAbsolutePath().normalize();
        log.info("Extracting Git diff...");
        try (GitRepository git = GitRepository.open(repo)) {
            if (!git.isClean()) {
                log.warn("Working tree is not clean. Structural analysis reads the files on disk and expects them to match HEAD.");
            }
            ObjectId base = git.resolveCommit(request.base());
            ObjectId head = git.resolveCommit(request.head());
            JavaDiff javaDiff = new DiffExtractor().extract(git, base, head);
            log.info("{} Java files changed.", javaDiff.javaFileCount());

            List<ChangedLine> changedLines = new DiffParser().parse(javaDiff.patch());
            ProjectModel model = new JavaProjectAnalyzer().analyze(repo);

            log.info("Detecting changed methods...");
            List<ChangedMethod> changedMethods = new ChangedMethodDetector().detect(
                    changedLines,
                    path -> git.readFile(head, path).orElse(null),
                    model.parser());
            if (changedMethods.isEmpty()) {
                log.warn("No changed methods mapped from the diff.");
            }

            log.info("Building call graph...");
            CallGraph callGraph = new CallGraphBuilder().build(model);
            log.info("{} methods analyzed.", model.methodIndex().size());
            log.info("{} call edges discovered.", callGraph.edgeCount());

            log.info("Calculating structural impact...");
            List<ImpactedMethod> impactedMethods = new ImpactAnalyzer().analyze(
                    changedMethods,
                    callGraph,
                    model.methodIndex(),
                    request.depth());
            String impactContext = new ImpactContextExtractor().extract(changedMethods, impactedMethods, callGraph);

            ReviewPromptBuilder prompts = new ReviewPromptBuilder();
            String promptC1 = null;
            String promptC2 = null;
            boolean buildC1 = request.dryRun() || request.mode().runC1();
            boolean buildC2 = request.dryRun() || request.mode().runC2();
            if (buildC1) {
                log.info("Building C1 prompt...");
                promptC1 = prompts.buildC1(javaDiff.patch());
            }
            if (buildC2) {
                log.info("Building C2 prompt...");
                promptC2 = prompts.buildC2(javaDiff.patch(), impactContext);
            }

            ReviewResult resultC1 = null;
            ReviewResult resultC2 = null;
            FatalReviewException failure = null;
            if (request.dryRun()) {
                log.info("Dry-run enabled. The LLM will not be called.");
            } else {
                LlmClient client = new OpenAiCompatibleLlmClient(request.llmConfig());
                if (request.mode().runC1()) {
                    try {
                        log.info("Calling LLM for C1...");
                        resultC1 = client.review(prompts.systemPrompt(), promptC1);
                    } catch (FatalReviewException exception) {
                        log.error("C1 failed: {}", exception.getMessage());
                        failure = exception;
                    }
                }
                if (request.mode().runC2()) {
                    try {
                        log.info("Calling LLM for C2...");
                        resultC2 = client.review(prompts.systemPrompt(), promptC2);
                    } catch (FatalReviewException exception) {
                        log.error("C2 failed: {}", exception.getMessage());
                        if (failure == null) {
                            failure = exception;
                        }
                    }
                }
            }

            ReviewRun run = new ReviewRun(
                    request,
                    base.getName(),
                    head.getName(),
                    javaDiff.patch(),
                    javaDiff.javaFileCount(),
                    javaDiff.skippedNonJava(),
                    changedMethods,
                    callGraph,
                    model.methodIndex().size(),
                    impactedMethods,
                    impactContext,
                    prompts.systemPrompt(),
                    promptC1,
                    promptC2,
                    resultC1,
                    resultC2);
            new ArtifactWriter().write(request.outputDir(), run);
            new ReportWriter().write(request.outputDir().resolve("report.md"), run);
            log.info("Artifacts written to {}", request.outputDir().toAbsolutePath().normalize());
            if (failure != null) {
                throw failure;
            }
            return run;
        }
    }

    private void validate(ReviewRequest request) {
        if (request.repo() == null) {
            throw new FatalReviewException("Repositório inexistente.");
        }
        if (request.base() == null || request.base().isBlank() || request.head() == null || request.head().isBlank()) {
            throw new FatalReviewException("Ref Git inválida.");
        }
        if (request.mode() == null) {
            throw new FatalReviewException("Modo inválido. Use diff, cia ou both.");
        }
        if (request.depth() < 1) {
            throw new FatalReviewException("--depth deve ser >= 1.");
        }
        if (request.outputDir() == null) {
            throw new FatalReviewException("Diretório de saída não informado.");
        }
        if (request.llmConfig() == null) {
            throw new FatalReviewException("Configuração do LLM inexistente.");
        }
    }
}
