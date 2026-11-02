package br.edu.impactreview.cli;

import br.edu.impactreview.FatalReviewException;
import br.edu.impactreview.llm.LlmConfig;
import br.edu.impactreview.model.ReviewMode;
import br.edu.impactreview.service.ReviewRequest;
import br.edu.impactreview.service.ReviewService;
import picocli.CommandLine.Command;
import picocli.CommandLine.Option;

import java.nio.file.Path;
import java.util.concurrent.Callable;

@Command(
        name = "review",
        mixinStandardHelpOptions = true,
        description = "Executa as condições C1 e/ou C2 sobre um intervalo Git."
)
public class ReviewCommand implements Callable<Integer> {
    @Option(names = "--repo", required = true, description = "Caminho do repositório Git.")
    private Path repo;

    @Option(names = "--base", required = true, description = "Ref Git da versão base.")
    private String base;

    @Option(names = "--head", required = true, description = "Ref Git da versão head.")
    private String head;

    @Option(names = "--mode", defaultValue = "both", description = "diff, cia ou both. Padrão: both.")
    private String mode;

    @Option(names = "--depth", defaultValue = "1", description = "Profundidade dos chamadores. Padrão: 1.")
    private int depth;

    @Option(names = "--dry-run", description = "Gera artefatos e prompts sem chamar o LLM.")
    private boolean dryRun;

    @Option(names = "--output", defaultValue = "output", description = "Diretório de saída. Padrão: output.")
    private Path output;

    @Override
    public Integer call() {
        try {
            ReviewRequest request = new ReviewRequest(
                    repo,
                    base,
                    head,
                    ReviewMode.parse(mode),
                    depth,
                    dryRun,
                    output,
                    LlmConfig.fromEnvironment());
            new ReviewService().execute(request);
            return 0;
        } catch (FatalReviewException exception) {
            System.err.println("Erro: " + exception.getMessage());
            return 1;
        }
    }
}
