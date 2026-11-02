package br.edu.impactreview;

import br.edu.impactreview.cli.ReviewCommand;
import picocli.CommandLine;

@CommandLine.Command(
        name = "impact-review",
        mixinStandardHelpOptions = true,
        version = "1.0.0",
        description = "Revisão de pull requests Java: diff-only versus diff com Change Impact Analysis.",
        subcommands = {ReviewCommand.class}
)
public class Main implements Runnable {
    public static void main(String[] args) {
        int code = new CommandLine(new Main()).execute(args);
        System.exit(code);
    }

    @Override
    public void run() {
        CommandLine.usage(this, System.out);
    }
}
