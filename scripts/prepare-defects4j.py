#!/usr/bin/env python3
"""
Prepara casos reais do Defects4J para analise estrutural no ImpactReview.

Fluxo por caso (Etapa B - sem modificacao dos patches originais):
1. Le metadados diretamente de active-bugs.csv.
2. Clona o repositorio alvo (--no-checkout, reutilizando clone local quando disponivel).
3. Faz checkout --detach da revisao fixed oficial do Defects4J.
4. Verifica aplicabilidade com `git apply --check` usando o `<id>.src.patch` original.
5. Aplica o patch original (fixed + patch = buggy) e cria commit local de reintroducao.
6. Valida pos-condicoes (HEAD~1 == revision.id.fixed e arvore de trabalho limpa).
7. Registra metadados e status no manifesto JSON externo aos repositorios dos casos.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEFECTS4J_DIR = PROJECT_ROOT / "data" / "defects4j"
DEFAULT_CASES_DIR = PROJECT_ROOT / "data" / "defects4j-cases"
DEFAULT_LOCAL_REPOS = {
    "Time": PROJECT_ROOT / "data" / "joda-time",
}
DEFAULT_REMOTE_REPOS = {
    "Time": "https://github.com/JodaOrg/joda-time.git",
}


def run_git(
    args: list[str],
    cwd: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = ["git"] + args
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        stderr = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Comando falhou ({' '.join(cmd)}): {stderr}")
    return result


def get_git_revision(repo_dir: Path) -> str:
    return run_git(["-C", str(repo_dir), "rev-parse", "HEAD"]).stdout.strip()


def load_active_bugs(defects4j_dir: Path, project: str) -> dict[int, dict[str, str]]:
    csv_path = defects4j_dir / "framework" / "projects" / project / "active-bugs.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"active-bugs.csv nao encontrado em {csv_path}")

    bugs: dict[int, dict[str, str]] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            bug_id = int(row["bug.id"])
            bugs[bug_id] = {
                "bug_id": bug_id,
                "case_id": f"{project}-{bug_id}",
                "revision_buggy_upstream": row["revision.id.buggy"].strip(),
                "revision_fixed": row["revision.id.fixed"].strip(),
                "report_id": row["report.id"].strip(),
                "report_url": row["report.url"].strip(),
            }
    return bugs


def parse_bug_selector(raw: str, project: str) -> int:
    value = raw.strip()
    prefix = f"{project}-"
    if value.lower().startswith(prefix.lower()):
        value = value[len(prefix) :]
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Identificador de bug invalido: '{raw}' (use ex.: 10 ou {project}-10)") from exc


def resolve_source_repo(project: str, explicit_source: str | None) -> tuple[str, bool]:
    if explicit_source:
        candidate = Path(explicit_source)
        if candidate.exists():
            return str(candidate.resolve()), True
        return explicit_source, False

    local_repo = DEFAULT_LOCAL_REPOS.get(project)
    if local_repo is not None and (local_repo / ".git").exists():
        return str(local_repo.resolve()), True

    remote = DEFAULT_REMOTE_REPOS.get(project)
    if remote:
        return remote, False

    raise ValueError(f"Repositorio-fonte nao configurado para o projeto '{project}'. Use --source-repo.")


def ensure_local_git_identity(case_dir: Path) -> None:
    name_res = run_git(["-C", str(case_dir), "config", "user.name"], check=False)
    email_res = run_git(["-C", str(case_dir), "config", "user.email"], check=False)
    if name_res.returncode != 0 or not name_res.stdout.strip():
        run_git(["-C", str(case_dir), "config", "user.name", "ImpactReview Dataset Bot"])
    if email_res.returncode != 0 or not email_res.stdout.strip():
        run_git(["-C", str(case_dir), "config", "user.email", "impactreview@local"])


def extract_patch_target_paths(patch_path: Path) -> list[str]:
    text = patch_path.read_text(encoding="utf-8", errors="replace")
    paths: list[str] = []
    seen: set[str] = set()
    for match in re.finditer(r"^(?:---|\+\+\+) [ab]/(.+)$", text, re.MULTILINE):
        rel = match.group(1).strip()
        if rel and rel != "/dev/null" and rel not in seen:
            seen.add(rel)
            paths.append(rel)
    return paths


def detect_patch_directory_prefix(case_dir: Path, patch_path: Path) -> tuple[str | None, str | None]:
    """
    Determina de forma deterministica o prefixo --directory necessario para aplicar o patch original.
    Retorna (prefix, error_message). prefix=None significa raiz do repositorio.
    """
    patch_abs = str(patch_path.resolve())

    root_check = run_git(["-C", str(case_dir), "apply", "--check", patch_abs], check=False)
    if root_check.returncode == 0:
        return None, None

    target_paths = extract_patch_target_paths(patch_path)
    if not target_paths:
        detail = root_check.stderr.strip() or root_check.stdout.strip()
        return None, f"git apply --check falhou na raiz e nao foi possivel extrair caminhos do patch: {detail}"

    tracked_files = run_git(["-C", str(case_dir), "ls-files"]).stdout.splitlines()
    tracked_set = set(tracked_files)

    first_suffix = "/" + target_paths[0]
    candidates: list[str] = []
    for tracked in tracked_files:
        if tracked.endswith(first_suffix):
            prefix = tracked[: -len(first_suffix)]
            if prefix and all(f"{prefix}/{rel}" in tracked_set for rel in target_paths):
                candidates.append(prefix)

    candidates = sorted(set(candidates))
    valid_prefixes: list[str] = []
    for prefix in candidates:
        check_res = run_git(
            ["-C", str(case_dir), "apply", f"--directory={prefix}", "--check", patch_abs],
            check=False,
        )
        if check_res.returncode == 0:
            valid_prefixes.append(prefix)

    if len(valid_prefixes) == 1:
        return valid_prefixes[0], None
    if len(valid_prefixes) > 1:
        return None, f"Prefixo de diretorio ambiguo para o patch: {valid_prefixes}"

    detail = root_check.stderr.strip() or root_check.stdout.strip()
    return None, (
        f"git apply --check falhou na raiz (candidatos testados: {candidates or 'nenhum'}): {detail}"
    )


def infer_prefix_from_changed_files(changed_files: list[str], patch_path: Path) -> str | None:
    target_paths = extract_patch_target_paths(patch_path)
    if not target_paths or not changed_files:
        return None
    changed_set = set(changed_files)
    if all(rel in changed_set for rel in target_paths):
        return None
    first_suffix = "/" + target_paths[0]
    for changed in changed_files:
        if changed.endswith(first_suffix):
            prefix = changed[: -len(first_suffix)]
            if prefix and all(f"{prefix}/{rel}" in changed_set for rel in target_paths):
                return prefix
    return None


def inspect_existing_case(
    case_dir: Path,
    expected_fixed: str,
    expected_subject: str,
    patch_path: Path,
) -> tuple[bool, dict[str, Any], str | None]:
    if not (case_dir / ".git").exists():
        return False, {}, f"Diretorio '{case_dir}' ja existe mas nao e um repositorio Git valido."

    status_res = run_git(["-C", str(case_dir), "status", "--porcelain"], check=False)
    if status_res.returncode != 0:
        return False, {}, f"Falha ao inspecionar git status em '{case_dir}': {status_res.stderr.strip()}"
    if status_res.stdout.strip():
        return False, {}, f"Arvore de trabalho suja em '{case_dir}'. Inspecione ou use --force para recriar."

    base_res = run_git(["-C", str(case_dir), "rev-parse", "HEAD~1"], check=False)
    head_res = run_git(["-C", str(case_dir), "rev-parse", "HEAD"], check=False)
    subj_res = run_git(["-C", str(case_dir), "log", "-1", "--pretty=%s"], check=False)
    if base_res.returncode != 0 or head_res.returncode != 0 or subj_res.returncode != 0:
        return False, {}, f"Historico Git incompleto em '{case_dir}'. Use --force para recriar."

    actual_base = base_res.stdout.strip()
    actual_head = head_res.stdout.strip()
    actual_subject = subj_res.stdout.strip()

    if actual_base != expected_fixed:
        return (
            False,
            {},
            f"HEAD~1 ({actual_base}) diverge da revisao fixed esperada ({expected_fixed}). Use --force para recriar.",
        )
    if actual_subject != expected_subject:
        return (
            False,
            {},
            f"Mensagem de HEAD ('{actual_subject}') diverge da esperada ('{expected_subject}'). Use --force para recriar.",
        )

    changed_files = [
        line.strip()
        for line in run_git(["-C", str(case_dir), "diff", "--name-only", "HEAD~1", "HEAD"]).stdout.splitlines()
        if line.strip()
    ]
    inferred_prefix = infer_prefix_from_changed_files(changed_files, patch_path)
    return (
        True,
        {
            "base_commit": actual_base,
            "head_commit": actual_head,
            "working_tree_clean": True,
            "changed_files": changed_files,
            "patch_directory_prefix": inferred_prefix,
        },
        None,
    )


def prepare_case(
    project: str,
    bug: dict[str, Any],
    defects4j_dir: Path,
    cases_dir: Path,
    source_repo: str,
    source_is_local: bool,
    force: bool,
) -> dict[str, Any]:
    bug_id = bug["bug_id"]
    case_id = bug["case_id"]
    revision_fixed = bug["revision_fixed"]
    case_dir = cases_dir / case_id
    patch_path = defects4j_dir / "framework" / "projects" / project / "patches" / f"{bug_id}.src.patch"
    commit_subject = f"Reintroduce Defects4J {case_id} bug"

    record: dict[str, Any] = {
        "case_id": case_id,
        "project": project,
        "bug_id": bug_id,
        "revision_fixed": revision_fixed,
        "revision_buggy_upstream": bug["revision_buggy_upstream"],
        "report_id": bug["report_id"],
        "report_url": bug["report_url"],
        "patch_path": str(patch_path.relative_to(PROJECT_ROOT))
        if patch_path.is_relative_to(PROJECT_ROOT)
        else str(patch_path),
        "patch_directory_prefix": None,
        "case_dir": str(case_dir.relative_to(PROJECT_ROOT))
        if case_dir.is_relative_to(PROJECT_ROOT)
        else str(case_dir),
        "source_repo": source_repo,
        "base_commit": None,
        "head_commit": None,
        "working_tree_clean": False,
        "changed_files": [],
        "preparation_status": "failed",
        "failure_reason": None,
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    if not patch_path.is_file():
        record["failure_reason"] = f"Patch original nao encontrado: {patch_path}"
        return record

    if case_dir.exists():
        if force:
            shutil.rmtree(case_dir)
        else:
            ok, info, err = inspect_existing_case(case_dir, revision_fixed, commit_subject, patch_path)
            if ok:
                record.update(info)
                record["preparation_status"] = "already_prepared"
                return record
            record["failure_reason"] = err
            return record

    cases_dir.mkdir(parents=True, exist_ok=True)

    try:
        clone_args = ["clone", "--no-checkout"]
        if source_is_local:
            clone_args.append("--local")
        clone_args.extend([source_repo, str(case_dir)])
        run_git(clone_args)

        run_git(["-C", str(case_dir), "checkout", "--detach", revision_fixed])

        prefix, prefix_err = detect_patch_directory_prefix(case_dir, patch_path)
        if prefix_err is not None:
            record["failure_reason"] = prefix_err
            return record

        patch_abs = str(patch_path.resolve())
        apply_args = ["-C", str(case_dir), "apply"]
        if prefix:
            apply_args.append(f"--directory={prefix}")
        apply_args.append(patch_abs)
        run_git(apply_args)

        ensure_local_git_identity(case_dir)
        run_git(["-C", str(case_dir), "add", "-u"])
        run_git(["-C", str(case_dir), "commit", "-m", commit_subject])

        ok, info, err = inspect_existing_case(case_dir, revision_fixed, commit_subject, patch_path)
        if not ok:
            record["failure_reason"] = f"Falha na verificacao pos-commit: {err}"
            return record

        record.update(info)
        record["patch_directory_prefix"] = prefix
        record["preparation_status"] = "prepared"
        return record
    except Exception as exc:  # noqa: BLE001
        record["failure_reason"] = str(exc)
        return record


def update_manifest(
    manifest_path: Path,
    defects4j_revision: str,
    project: str,
    new_records: list[dict[str, Any]],
) -> dict[str, Any]:
    existing_cases: dict[str, dict[str, Any]] = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in loaded.get("cases", []):
                if "case_id" in item:
                    existing_cases[item["case_id"]] = item
        except json.JSONDecodeError:
            pass

    for rec in new_records:
        existing_cases[rec["case_id"]] = rec

    ordered_cases = sorted(
        existing_cases.values(),
        key=lambda item: (item.get("project", ""), int(item.get("bug_id", 0))),
    )

    manifest = {
        "schema_version": 1,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": project,
        "defects4j_revision": defects4j_revision,
        "total_cases_recorded": len(ordered_cases),
        "cases": ordered_cases,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepara casos do Defects4J (fixed + patch original = buggy) para o ImpactReview."
    )
    parser.add_argument("--project", default="Time", help="Projeto Defects4J (padrao: Time).")
    parser.add_argument(
        "--bug",
        action="append",
        dest="bugs",
        help="Identificador do bug (ex.: 10 ou Time-10). Pode ser repetido.",
    )
    parser.add_argument("--all", action="store_true", help="Prepara todos os bugs ativos de active-bugs.csv.")
    parser.add_argument(
        "--defects4j-dir",
        type=Path,
        default=DEFAULT_DEFECTS4J_DIR,
        help="Caminho do repositorio Defects4J (padrao: data/defects4j).",
    )
    parser.add_argument(
        "--cases-dir",
        type=Path,
        default=DEFAULT_CASES_DIR,
        help="Diretorio de destino dos casos preparados (padrao: data/defects4j-cases).",
    )
    parser.add_argument(
        "--source-repo",
        default=None,
        help="Clone local ou URL do repositorio alvo (padrao: data/joda-time se existir).",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Caminho do manifesto JSON (padrao: <cases-dir>/manifest.json).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Remove e recria o diretorio do caso se ja existir.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.bugs and not args.all:
        parser.error("Informe pelo menos um --bug <id> ou use --all.")
    if args.bugs and args.all:
        parser.error("Nao combine --bug com --all.")

    defects4j_dir = args.defects4j_dir.resolve()
    cases_dir = args.cases_dir.resolve()
    manifest_path = (args.manifest or (cases_dir / "manifest.json")).resolve()

    if not (defects4j_dir / ".git").exists():
        print(f"[ERRO] Repositorio Defects4J nao encontrado em: {defects4j_dir}", file=sys.stderr)
        return 1

    defects4j_rev = get_git_revision(defects4j_dir)
    active_bugs = load_active_bugs(defects4j_dir, args.project)
    source_repo, source_is_local = resolve_source_repo(args.project, args.source_repo)

    if args.all:
        selected_ids = sorted(active_bugs.keys())
    else:
        selected_ids = []
        for raw in args.bugs:
            bug_id = parse_bug_selector(raw, args.project)
            if bug_id not in active_bugs:
                print(
                    f"[ERRO] Bug {args.project}-{bug_id} nao consta em active-bugs.csv.",
                    file=sys.stderr,
                )
                return 1
            if bug_id not in selected_ids:
                selected_ids.append(bug_id)

    print(f"Defects4J revision : {defects4j_rev}")
    print(f"Project            : {args.project}")
    print(f"Source repository  : {source_repo} ({'local' if source_is_local else 'remote'})")
    print(f"Selected cases     : {len(selected_ids)}")
    print("")

    results: list[dict[str, Any]] = []
    failures = 0

    for bug_id in selected_ids:
        bug = active_bugs[bug_id]
        record = prepare_case(
            project=args.project,
            bug=bug,
            defects4j_dir=defects4j_dir,
            cases_dir=cases_dir,
            source_repo=source_repo,
            source_is_local=source_is_local,
            force=args.force,
        )
        results.append(record)
        status = record["preparation_status"]
        if status in ("prepared", "already_prepared"):
            prefix_label = record["patch_directory_prefix"] or "<root>"
            print(
                f"[OK]   {record['case_id']:<8} status={status:<16} "
                f"fixed={record['base_commit'][:10]} head={record['head_commit'][:10]} "
                f"prefix={prefix_label} files={len(record['changed_files'])}"
            )
        else:
            failures += 1
            print(
                f"[FAIL] {record['case_id']:<8} reason={record['failure_reason']}",
                file=sys.stderr,
            )

    update_manifest(manifest_path, defects4j_rev, args.project, results)
    print("")
    print(f"Manifesto atualizado em: {manifest_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
