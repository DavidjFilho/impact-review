package br.edu.impactreview.git;

import br.edu.impactreview.FatalReviewException;
import org.eclipse.jgit.api.Git;
import org.eclipse.jgit.lib.ObjectId;
import org.eclipse.jgit.lib.ObjectLoader;
import org.eclipse.jgit.lib.Repository;
import org.eclipse.jgit.revwalk.RevCommit;
import org.eclipse.jgit.revwalk.RevWalk;
import org.eclipse.jgit.treewalk.TreeWalk;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

public final class GitRepository implements AutoCloseable {
    private final Git git;

    private GitRepository(Git git) {
        this.git = git;
    }

    public static GitRepository open(Path path) {
        if (path == null || !Files.isDirectory(path)) {
            throw new FatalReviewException("Repositório inexistente: " + path);
        }
        try {
            return new GitRepository(Git.open(path.toFile()));
        } catch (IOException exception) {
            throw new FatalReviewException("Repositório Git inválido: " + path + ". " + exception.getMessage());
        }
    }

    public Git git() {
        return git;
    }

    public Repository repository() {
        return git.getRepository();
    }

    public ObjectId resolveCommit(String ref) {
        if (ref == null || ref.isBlank()) {
            throw new FatalReviewException("Ref Git inválida.");
        }
        try {
            ObjectId id = repository().resolve(ref);
            if (id == null) {
                throw new FatalReviewException("Ref Git inválida: " + ref);
            }
            try (RevWalk walk = new RevWalk(repository())) {
                return walk.parseCommit(id).getId();
            }
        } catch (FatalReviewException exception) {
            throw exception;
        } catch (IOException exception) {
            throw new FatalReviewException("Ref Git inválida: " + ref + ". " + exception.getMessage());
        }
    }

    public Optional<String> readFile(ObjectId commitId, String relativePath) {
        String path = relativePath.replace('\\', '/');
        try (RevWalk walk = new RevWalk(repository())) {
            RevCommit commit = walk.parseCommit(commitId);
            try (TreeWalk treeWalk = TreeWalk.forPath(repository(), path, commit.getTree())) {
                if (treeWalk == null) {
                    return Optional.empty();
                }
                ObjectLoader loader = repository().open(treeWalk.getObjectId(0));
                return Optional.of(new String(loader.getBytes(), StandardCharsets.UTF_8));
            }
        } catch (IOException exception) {
            throw new FatalReviewException("Falha ao ler " + path + " no commit " + commitId.getName() + ".");
        }
    }

    public boolean isClean() {
        try {
            return git.status().call().isClean();
        } catch (Exception exception) {
            return true;
        }
    }

    @Override
    public void close() {
        git.close();
    }
}
