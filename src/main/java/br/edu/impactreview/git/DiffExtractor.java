package br.edu.impactreview.git;

import br.edu.impactreview.FatalReviewException;
import org.eclipse.jgit.diff.DiffEntry;
import org.eclipse.jgit.diff.DiffFormatter;
import org.eclipse.jgit.diff.RawTextComparator;
import org.eclipse.jgit.lib.ObjectId;
import org.eclipse.jgit.lib.ObjectReader;
import org.eclipse.jgit.lib.Repository;
import org.eclipse.jgit.revwalk.RevCommit;
import org.eclipse.jgit.revwalk.RevWalk;
import org.eclipse.jgit.treewalk.AbstractTreeIterator;
import org.eclipse.jgit.treewalk.CanonicalTreeParser;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class DiffExtractor {
    private static final Logger log = LoggerFactory.getLogger(DiffExtractor.class);

    public JavaDiff extract(GitRepository gitRepository, ObjectId base, ObjectId head) {
        try {
            List<DiffEntry> entries = gitRepository.git().diff()
                    .setOldTree(tree(gitRepository.repository(), base))
                    .setNewTree(tree(gitRepository.repository(), head))
                    .call();
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            int javaFiles = 0;
            int skipped = 0;
            try (DiffFormatter formatter = new DiffFormatter(output)) {
                formatter.setRepository(gitRepository.repository());
                formatter.setDiffComparator(RawTextComparator.DEFAULT);
                formatter.setDetectRenames(true);
                for (DiffEntry entry : entries) {
                    if (!isJava(entry)) {
                        skipped++;
                        log.info("Skipping non-Java file: {}", displayPath(entry));
                        continue;
                    }
                    formatter.format(entry);
                    javaFiles++;
                }
            }
            if (javaFiles == 0) {
                log.warn("No Java files changed between the selected refs.");
            }
            return new JavaDiff(output.toString(StandardCharsets.UTF_8), javaFiles, skipped);
        } catch (FatalReviewException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new FatalReviewException("Impossibilidade de gerar o diff: " + exception.getMessage());
        }
    }

    private boolean isJava(DiffEntry entry) {
        return displayPath(entry).endsWith(".java");
    }

    private String displayPath(DiffEntry entry) {
        if (entry.getChangeType() == DiffEntry.ChangeType.DELETE) {
            return entry.getOldPath();
        }
        return entry.getNewPath();
    }

    private AbstractTreeIterator tree(Repository repository, ObjectId commitId) throws IOException {
        try (RevWalk walk = new RevWalk(repository)) {
            RevCommit commit = walk.parseCommit(commitId);
            CanonicalTreeParser parser = new CanonicalTreeParser();
            try (ObjectReader reader = repository.newObjectReader()) {
                parser.reset(reader, commit.getTree());
            }
            return parser;
        }
    }
}
