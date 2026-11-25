#!/usr/bin/env python3
"""
Executa a validacao estrutural (dry-run) do ImpactReview sobre casos preparados do Defects4J.

Responsabilidades:
- Le o manifesto de preparacao (`data/defects4j-cases/manifest.json`).
- Executa `java -jar target/impact-review.jar review --mode both --depth 1 --dry-run`
  sobre cada caso selecionado (sem chamar LLMs).
- Salva o log completo (`dry-run.log`) e inspeciona os 8 artefatos esperados.
- Extrai metricas estruturais, arestas RESOLVED/HEURISTIC relevantes aos metodos modificados,
  source roots (`src/main/java`) presentes no caso e contagem/amostra de warnings.
- Atualiza o manifesto consolidado (`output/defects4j/manifest.json`) e o resumo
  legivel (`output/defects4j/summary.md`).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JAR_PATH = PROJECT_ROOT / "target" / "impact-review.jar"
DEFAULT_PREP_MANIFEST = PROJECT_ROOT / "data" / "defects4j-cases" / "manifest.json"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "defects4j"

REQUIRED_ARTIFACTS = [
    "diff.patch",
    "changed-methods.json",
    "call-graph.json",
    "impacted-methods.json",
    "impact-context.txt",
    "prompt-c1.txt",
    "prompt-c2.txt",
    "report.md",
]

NON_EMPTY_ARTIFACTS = {
    "diff.patch",
    "prompt-c1.txt",
    "prompt-c2.txt",
    "report.md",
}

IGNORED_DIRS = {"target", ".git", "output", ".idea"}


def parse_bug_selector(raw: str, project: str) -> str:
    value = raw.strip()
    prefix = f"{project}-"
    if value.lower().startswith(prefix.lower()):
        value = value[len(prefix) :]
    try:
        bug_id = int(value)
    except ValueError as exc:
        raise ValueError(f"Identificador de bug invalido: '{raw}' (use ex.: 10 ou {project}-10)") from exc
    return f"{project}-{bug_id}"


def find_source_roots(case_dir: Path) -> list[str]:
    """Replica a descoberta de diretorios src/main/java do JavaProjectAnalyzer."""
    roots: list[str] = []
    for candidate in sorted(case_dir.rglob("java")):
        if not candidate.is_dir():
            continue
        rel_parts = candidate.relative_to(case_dir).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        if len(rel_parts) >= 3 and rel_parts[-3:] == ("src", "main", "java"):
            roots.append("/".join(rel_parts))
    return sorted(roots)


def extract_warnings(log_text: str) -> tuple[list[str], dict[str, int]]:
    warnings: list[str] = []
    categories: Counter[str] = Counter()
    for line in log_text.splitlines():
        if "[WARN]" in line or " WARN " in line:
            clean = line.strip()
            warnings.append(clean)
            if "Could not resolve" in clean:
                categories["unresolved_symbol"] += 1
            elif "Heuristic resolution:" in clean:
                categories["heuristic_resolution"] += 1
            elif "Ambiguous call" in clean:
                categories["ambiguous_call"] += 1
            elif "Impacted method limit" in clean:
                categories["impacted_limit_reached"] += 1
            elif "Working tree is not clean" in clean:
                categories["dirty_working_tree"] += 1
            elif "No changed methods mapped" in clean:
                categories["no_changed_methods"] += 1
            elif "No method mapped for" in clean:
                categories["unmapped_diff_line"] += 1
            elif "Duplicate method id" in clean:
                categories["duplicate_method_id"] += 1
            else:
                categories["other"] += 1
    return warnings, dict(sorted(categories.items()))


def count_java_files_in_diff(diff_text: str) -> int:
    files = set()
    for match in re.finditer(r"^\+\+\+ b/(.+\.java)$", diff_text, re.MULTILINE):
        files.add(match.group(1).strip())
    return len(files)


def inspect_artifacts(case_output_dir: Path) -> tuple[dict[str, Any], list[str]]:
    missing: list[str] = []
    empty_required: list[str] = []

    for filename in REQUIRED_ARTIFACTS:
        path = case_output_dir / filename
        if not path.is_file():
            missing.append(filename)
        elif filename in NON_EMPTY_ARTIFACTS and path.stat().st_size == 0:
            empty_required.append(filename)

    problems: list[str] = []
    if missing:
        problems.append(f"Artefatos ausentes: {', '.join(missing)}")
    if empty_required:
        problems.append(f"Artefatos obrigatorios vazios: {', '.join(empty_required)}")
    if problems:
        return {}, problems

    diff_text = (case_output_dir / "diff.patch").read_text(encoding="utf-8", errors="replace")
    changed_methods = json.loads((case_output_dir / "changed-methods.json").read_text(encoding="utf-8"))
    call_graph = json.loads((case_output_dir / "call-graph.json").read_text(encoding="utf-8"))
    impacted_methods = json.loads((case_output_dir / "impacted-methods.json").read_text(encoding="utf-8"))
    prompt_c1 = (case_output_dir / "prompt-c1.txt").read_text(encoding="utf-8", errors="replace")
    prompt_c2 = (case_output_dir / "prompt-c2.txt").read_text(encoding="utf-8", errors="replace")

    changed_ids = [item["id"] for item in changed_methods]
    changed_id_set = set(changed_ids)
    impacted_ids = [item["id"] for item in impacted_methods]
    impacted_id_set = set(impacted_ids)

    edges = call_graph.get("edges", [])
    global_resolution = Counter(edge.get("resolution", "UNKNOWN") for edge in edges)

    relevant_edges: list[dict[str, str]] = []
    relevant_resolution: Counter[str] = Counter()
    for edge in edges:
        callee = edge.get("callee")
        caller = edge.get("caller")
        resolution = edge.get("resolution", "UNKNOWN")
        if callee in changed_id_set:
            relevant_resolution[resolution] += 1
            relevant_edges.append(
                {
                    "caller": caller,
                    "callee": callee,
                    "resolution": resolution,
                    "caller_in_impacted": caller in impacted_id_set,
                }
            )

    relevant_edges.sort(key=lambda e: (e["callee"], e["caller"], e["resolution"]))

    metrics = {
        "artifacts_verified": REQUIRED_ARTIFACTS,
        "java_files_changed": count_java_files_in_diff(diff_text),
        "changed_methods_count": len(changed_methods),
        "changed_method_ids": changed_ids,
        "methods_analyzed": int(call_graph.get("methodsAnalyzed", 0)),
        "call_edges_count": int(call_graph.get("edgeCount", len(edges))),
        "global_edges_resolved": int(global_resolution.get("RESOLVED", 0)),
        "global_edges_heuristic": int(global_resolution.get("HEURISTIC", 0)),
        "impacted_methods_count": len(impacted_methods),
        "impacted_method_ids": impacted_ids,
        "impacted_limit_reached": len(impacted_methods) >= 10,
        "relevant_edges_total": len(relevant_edges),
        "relevant_edges_resolved": int(relevant_resolution.get("RESOLVED", 0)),
        "relevant_edges_heuristic": int(relevant_resolution.get("HEURISTIC", 0)),
        "relevant_edges": relevant_edges,
        "prompt_c1_chars": len(prompt_c1),
        "prompt_c2_chars": len(prompt_c2),
    }
    return metrics, []


def validate_case(
    prep_record: dict[str, Any],
    jar_path: Path,
    output_dir: Path,
    depth: int,
) -> dict[str, Any]:
    case_id = prep_record["case_id"]
    prep_status = prep_record.get("preparation_status")
    case_dir = (PROJECT_ROOT / prep_record["case_dir"]).resolve() if prep_record.get("case_dir") else None
    case_output_dir = output_dir / case_id

    result: dict[str, Any] = {
        "case_id": case_id,
        "project": prep_record.get("project"),
        "bug_id": prep_record.get("bug_id"),
        "revision_fixed": prep_record.get("revision_fixed"),
        "revision_buggy_upstream": prep_record.get("revision_buggy_upstream"),
        "base_commit": prep_record.get("base_commit"),
        "head_commit": prep_record.get("head_commit"),
        "report_id": prep_record.get("report_id"),
        "report_url": prep_record.get("report_url"),
        "patch_path": prep_record.get("patch_path"),
        "patch_directory_prefix": prep_record.get("patch_directory_prefix"),
        "case_dir": prep_record.get("case_dir"),
        "output_dir": str(case_output_dir.relative_to(PROJECT_ROOT))
        if case_output_dir.is_relative_to(PROJECT_ROOT)
        else str(case_output_dir),
        "source_roots": [],
        "preparation_status": prep_status,
        "dry_run_status": "failed",
        "failure_reason": None,
        "duration_seconds": None,
        "has_warnings": False,
        "warnings_count": 0,
        "warning_categories": {},
        "warning_samples": [],
        "validated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    if prep_status not in ("prepared", "already_prepared") or case_dir is None or not case_dir.is_dir():
        result["dry_run_status"] = "skipped_unprepared"
        result["failure_reason"] = (
            prep_record.get("failure_reason") or f"Caso nao preparado (status={prep_status})."
        )
        return result

    result["source_roots"] = find_source_roots(case_dir)
    case_output_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "java",
        "-jar",
        str(jar_path),
        "review",
        "--repo",
        str(case_dir),
        "--base",
        "HEAD~1",
        "--head",
        "HEAD",
        "--mode",
        "both",
        "--depth",
        str(depth),
        "--output",
        str(case_output_dir),
        "--dry-run",
    ]

    start = time.monotonic()
    proc = subprocess.run(cmd, text=True, capture_output=True, check=False)
    elapsed = round(time.monotonic() - start, 2)
    result["duration_seconds"] = elapsed

    combined_log = (proc.stdout or "") + ("\n" if proc.stdout and proc.stderr else "") + (proc.stderr or "")
    (case_output_dir / "dry-run.log").write_text(combined_log, encoding="utf-8")

    warnings, warning_categories = extract_warnings(combined_log)
    result["has_warnings"] = len(warnings) > 0
    result["warnings_count"] = len(warnings)
    result["warning_categories"] = warning_categories
    result["warning_samples"] = warnings[:10]

    if proc.returncode != 0:
        tail = "\n".join(combined_log.strip().splitlines()[-5:])
        result["dry_run_status"] = "failed"
        result["failure_reason"] = f"ImpactReview retornou codigo {proc.returncode}: {tail}"
        return result

    metrics, problems = inspect_artifacts(case_output_dir)
    if problems:
        result["dry_run_status"] = "failed"
        result["failure_reason"] = "; ".join(problems)
        return result

    result.update(metrics)
    result["dry_run_status"] = "ok"
    return result


def update_validation_manifest(
    manifest_path: Path,
    defects4j_revision: str,
    project: str,
    depth: int,
    new_records: list[dict[str, Any]],
) -> dict[str, Any]:
    existing: dict[str, dict[str, Any]] = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in loaded.get("cases", []):
                if "case_id" in item:
                    existing[item["case_id"]] = item
        except json.JSONDecodeError:
            pass

    for rec in new_records:
        existing[rec["case_id"]] = rec

    ordered = sorted(existing.values(), key=lambda x: (x.get("project", ""), int(x.get("bug_id", 0))))

    status_counts = Counter(item.get("dry_run_status", "unknown") for item in ordered)
    summary = {
        "total_cases": len(ordered),
        "dry_run_ok": int(status_counts.get("ok", 0)),
        "dry_run_failed": int(status_counts.get("failed", 0)),
        "skipped_unprepared": int(status_counts.get("skipped_unprepared", 0)),
        "cases_with_zero_changed_methods": sum(
            1 for item in ordered if item.get("dry_run_status") == "ok" and item.get("changed_methods_count", 0) == 0
        ),
        "cases_with_zero_impacted_methods": sum(
            1 for item in ordered if item.get("dry_run_status") == "ok" and item.get("impacted_methods_count", 0) == 0
        ),
        "cases_hitting_impacted_limit": sum(
            1 for item in ordered if item.get("dry_run_status") == "ok" and item.get("impacted_limit_reached")
        ),
        "cases_with_warnings": sum(1 for item in ordered if item.get("has_warnings")),
        "cases_with_relevant_heuristic_edges": sum(
            1 for item in ordered if item.get("relevant_edges_heuristic", 0) > 0
        ),
    }

    manifest = {
        "schema_version": 1,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": project,
        "defects4j_revision": defects4j_revision,
        "cia_mode": "both",
        "cia_depth": depth,
        "dry_run": True,
        "summary": summary,
        "cases": ordered,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def write_summary_markdown(summary_path: Path, manifest: dict[str, Any]) -> None:
    s = manifest["summary"]
    lines = [
        f"# Defects4J Structural Validation Summary ({manifest['project']})",
        "",
        f"- **Defects4J revision:** `{manifest['defects4j_revision']}`",
        f"- **Mode / Depth:** `{manifest['cia_mode']}` / `{manifest['cia_depth']}` (`dry-run`)",
        f"- **Updated (UTC):** `{manifest['updated_at_utc']}`",
        "",
        "## Overview",
        "",
        f"- Total cases recorded: **{s['total_cases']}**",
        f"- Dry-run OK: **{s['dry_run_ok']}** | Failed: **{s['dry_run_failed']}** | Skipped (unprepared): **{s['skipped_unprepared']}**",
        f"- Cases with 0 changed methods mapped: **{s['cases_with_zero_changed_methods']}**",
        f"- Cases with 0 impacted callers: **{s['cases_with_zero_impacted_methods']}**",
        f"- Cases hitting global caller limit (10): **{s['cases_hitting_impacted_limit']}**",
        f"- Cases with relevant `HEURISTIC` edges: **{s['cases_with_relevant_heuristic_edges']}**",
        f"- Cases with log warnings: **{s['cases_with_warnings']}**",
        "",
        "## Per-case Results",
        "",
        "| Case | Prefix | Source Roots | Java Files | Changed Methods | Indexed | Edges | Callers | Rel. RES/HEUR | Warnings | Status |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---:|---|",
    ]

    for c in manifest["cases"]:
        prefix = c.get("patch_directory_prefix") or "`<root>`"
        roots = ", ".join(f"`{r}`" for r in c.get("source_roots", [])) or "-"
        if c.get("dry_run_status") == "ok":
            rel_edges = f"{c.get('relevant_edges_resolved', 0)}/{c.get('relevant_edges_heuristic', 0)}"
            lines.append(
                f"| {c['case_id']} | {prefix} | {roots} | {c.get('java_files_changed', 0)} | "
                f"{c.get('changed_methods_count', 0)} | {c.get('methods_analyzed', 0)} | "
                f"{c.get('call_edges_count', 0)} | {c.get('impacted_methods_count', 0)} | "
                f"{rel_edges} | {c.get('warnings_count', 0)} | `ok` |"
            )
        else:
            reason = (c.get("failure_reason") or "").replace("|", "/")
            lines.append(
                f"| {c['case_id']} | {prefix} | {roots} | - | - | - | - | - | - | "
                f"{c.get('warnings_count', 0)} | `{c.get('dry_run_status')}` ({reason}) |"
            )

    lines.append("")
    summary_path.write_text("\n".join(lines), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Executa dry-run do ImpactReview sobre casos preparados do Defects4J e gera manifesto estrutural."
    )
    parser.add_argument("--project", default="Time", help="Projeto Defects4J (padrao: Time).")
    parser.add_argument(
        "--bug",
        action="append",
        dest="bugs",
        help="Identificador do bug (ex.: 10 ou Time-10). Pode ser repetido.",
    )
    parser.add_argument("--all", action="store_true", help="Valida todos os casos presentes no manifesto de preparacao.")
    parser.add_argument(
        "--prep-manifest",
        type=Path,
        default=DEFAULT_PREP_MANIFEST,
        help="Caminho do manifesto gerado por prepare-defects4j.py (padrao: data/defects4j-cases/manifest.json).",
    )
    parser.add_argument(
        "--jar",
        type=Path,
        default=DEFAULT_JAR_PATH,
        help="Caminho do JAR do ImpactReview (padrao: target/impact-review.jar).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Diretorio de saida dos dry-runs e manifesto (padrao: output/defects4j).",
    )
    parser.add_argument("--depth", type=int, default=1, help="Profundidade do CIA (padrao: 1).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.bugs and not args.all:
        parser.error("Informe pelo menos um --bug <id> ou use --all.")
    if args.bugs and args.all:
        parser.error("Nao combine --bug com --all.")

    prep_manifest_path = args.prep_manifest.resolve()
    jar_path = args.jar.resolve()
    output_dir = args.output_dir.resolve()

    if not prep_manifest_path.is_file():
        print(f"[ERRO] Manifesto de preparacao nao encontrado: {prep_manifest_path}", file=sys.stderr)
        return 1
    if not jar_path.is_file():
        print(f"[ERRO] JAR nao encontrado: {jar_path}. Execute 'mvn clean package'.", file=sys.stderr)
        return 1

    prep_data = json.loads(prep_manifest_path.read_text(encoding="utf-8"))
    prep_by_id = {item["case_id"]: item for item in prep_data.get("cases", [])}
    defects4j_rev = prep_data.get("defects4j_revision", "unknown")

    if args.all:
        selected_ids = sorted(
            [cid for cid, item in prep_by_id.items() if item.get("project") == args.project],
            key=lambda cid: int(prep_by_id[cid]["bug_id"]),
        )
    else:
        selected_ids = []
        for raw in args.bugs:
            cid = parse_bug_selector(raw, args.project)
            if cid not in prep_by_id:
                print(
                    f"[ERRO] Caso {cid} nao encontrado em {prep_manifest_path}. Execute prepare-defects4j.py primeiro.",
                    file=sys.stderr,
                )
                return 1
            if cid not in selected_ids:
                selected_ids.append(cid)

    print(f"Defects4J revision : {defects4j_rev}")
    print(f"ImpactReview JAR   : {jar_path}")
    print(f"Output directory   : {output_dir}")
    print(f"Selected cases     : {len(selected_ids)} (mode=both, depth={args.depth}, dry-run)")
    print("")

    results: list[dict[str, Any]] = []
    failures = 0

    for cid in selected_ids:
        rec = validate_case(prep_by_id[cid], jar_path, output_dir, args.depth)
        results.append(rec)
        if rec["dry_run_status"] == "ok":
            print(
                f"[OK]   {cid:<8} files={rec['java_files_changed']} "
                f"changed={rec['changed_methods_count']} "
                f"indexed={rec['methods_analyzed']} edges={rec['call_edges_count']} "
                f"callers={rec['impacted_methods_count']} "
                f"rel(RES/HEUR)={rec['relevant_edges_resolved']}/{rec['relevant_edges_heuristic']} "
                f"warns={rec['warnings_count']} ({rec['duration_seconds']}s)"
            )
        else:
            failures += 1
            print(
                f"[FAIL] {cid:<8} status={rec['dry_run_status']} reason={rec['failure_reason']}",
                file=sys.stderr,
            )

    manifest_path = output_dir / "manifest.json"
    summary_path = output_dir / "summary.md"
    manifest = update_validation_manifest(manifest_path, defects4j_rev, args.project, args.depth, results)
    write_summary_markdown(summary_path, manifest)

    print("")
    print(f"Manifesto atualizado em : {manifest_path}")
    print(f"Resumo atualizado em    : {summary_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
