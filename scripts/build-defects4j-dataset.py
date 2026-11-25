#!/usr/bin/env python3
"""
Fixa a amostra experimental de 50 casos reais do Defects4J (seed fixa, reproduzivel),
classifica os casos por Densidade de Chamadores (estratificacao principal) e gera os
oraculos objetivos fundamentados nos artefatos oficiais do Defects4J (sem uso de LLMs).

Saidas geradas em `output/defects4j-experiment/`:
- `dataset-50.json`: manifesto oficial da amostra de 50 casos + funil completo de elegibilidade.
- `dataset-50.md`: relatorio legivel agrupado por Densidade de Chamadores (low / medium / high).
- `oracles/<case_id>.json`: 50 oraculos objetivos extraidos de trigger_tests, commit fixed e patch.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEFECTS4J_DIR = PROJECT_ROOT / "data" / "defects4j"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "defects4j-experiment"

DEFAULT_MANIFESTS = [
    PROJECT_ROOT / "output" / "defects4j" / "manifest.json",
    PROJECT_ROOT / "output" / "defects4j-csv" / "manifest.json",
    PROJECT_ROOT / "output" / "defects4j-gson" / "manifest.json",
    PROJECT_ROOT / "output" / "defects4j-jacksoncore" / "manifest.json",
]

DENSITY_ORDER = ["low", "medium", "high"]
DENSITY_LABELS = {
    "low": "Baixa (1 chamador)",
    "medium": "Media (2-5 chamadores)",
    "high": "Alta (6-10 chamadores)",
}


def classify_caller_density(callers_count: int) -> str:
    if callers_count <= 1:
        return "low"
    if callers_count <= 5:
        return "medium"
    return "high"


def classify_patch_change_type(patch_path: Path) -> tuple[str, int, int]:
    text = patch_path.read_text(encoding="utf-8", errors="replace")
    in_hunk = False
    adds = 0
    dels = 0
    for line in text.splitlines():
        if line.startswith("@@ "):
            in_hunk = True
            continue
        if line.startswith(("diff --git ", "--- ", "+++ ")):
            in_hunk = False
            continue
        if in_hunk:
            if line.startswith("+"):
                adds += 1
            elif line.startswith("-"):
                dels += 1
    if dels > 0 and adds == 0:
        return "deletion_only", adds, dels
    if adds > 0 and dels == 0:
        return "addition_only", adds, dels
    return "mixed", adds, dels


def parse_trigger_tests(trigger_file: Path) -> list[dict[str, Any]]:
    if not trigger_file.is_file():
        return []

    raw = trigger_file.read_text(encoding="utf-8", errors="replace")
    tests: list[dict[str, Any]] = []
    current_name: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_name is None:
            return
        exc_type = None
        exc_message = ""
        stack_head: list[str] = []
        for line in current_lines:
            stripped = line.strip()
            if not stripped:
                continue
            if exc_type is None and not stripped.startswith("at "):
                m = re.match(r"^([a-zA-Z0-9_.$]+(?:Error|Exception))(?::\s*(.*))?$", stripped)
                if m:
                    exc_type = m.group(1)
                    exc_message = (m.group(2) or "").strip()
                else:
                    exc_message = (exc_message + " " + stripped).strip()
            elif stripped.startswith("at ") and len(stack_head) < 5:
                stack_head.append(stripped)
        tests.append(
            {
                "test_name": current_name,
                "exception_type": exc_type,
                "exception_simple_name": exc_type.split(".")[-1] if exc_type else None,
                "message": exc_message[:500],
                "stack_trace_head": stack_head,
            }
        )

    for line in raw.splitlines():
        if line.startswith("--- "):
            flush()
            current_name = line[4:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    flush()
    return tests


def classify_trigger_symptom(trigger_tests: list[dict[str, Any]]) -> str:
    if not trigger_tests:
        return "unknown"
    simple_names = [t.get("exception_simple_name") or "" for t in trigger_tests]
    primary = next((name for name in simple_names if name), "")
    if primary in ("AssertionFailedError", "AssertionError", "ComparisonFailure"):
        return "assertion_value_mismatch"
    if primary in (
        "NullPointerException",
        "IllegalArgumentException",
        "IllegalStateException",
        "ArithmeticException",
        "UnsupportedOperationException",
        "ClassCastException",
    ):
        return "contract_validation_exception"
    if primary:
        return "parsing_bounds_or_domain_exception"
    return "other"


def get_fixed_commit_message(case_dir: Path, fixed_commit: str) -> str:
    if not case_dir.is_dir():
        return ""
    res = subprocess.run(
        ["git", "-C", str(case_dir), "log", "-1", "--pretty=%B", fixed_commit],
        text=True,
        capture_output=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else ""


def build_oracle(case: dict[str, Any], defects4j_dir: Path) -> dict[str, Any]:
    project = case["project"]
    bug_id = int(case["bug_id"])
    case_id = case["case_id"]
    case_dir = PROJECT_ROOT / case["case_dir"]
    patch_path = PROJECT_ROOT / case["patch_path"]
    trigger_file = defects4j_dir / "framework" / "projects" / project / "trigger_tests" / str(bug_id)

    change_type, lines_added, lines_removed = classify_patch_change_type(patch_path)
    trigger_tests = parse_trigger_tests(trigger_file)
    symptom = classify_trigger_symptom(trigger_tests)
    fixed_msg = get_fixed_commit_message(case_dir, case["base_commit"])
    density = classify_caller_density(int(case["impacted_methods_count"]))

    return {
        "schema_version": 1,
        "oracle_source": "defects4j_ground_truth",
        "case_id": case_id,
        "project": project,
        "bug_id": bug_id,
        "stratification": {
            "caller_density": density,
            "caller_density_label": DENSITY_LABELS[density],
            "impacted_callers_count": int(case["impacted_methods_count"]),
            "impacted_limit_reached": bool(case.get("impacted_limit_reached", False)),
            "patch_change_type": change_type,
            "file_scope": "single_file" if int(case["java_files_changed"]) == 1 else "multi_file",
            "trigger_symptom": symptom,
        },
        "provenance": {
            "revision_fixed": case["revision_fixed"],
            "revision_buggy_upstream": case["revision_buggy_upstream"],
            "base_commit_fixed": case["base_commit"],
            "head_commit_buggy": case["head_commit"],
            "report_id": case["report_id"],
            "report_url": case["report_url"],
            "patch_path": case["patch_path"],
            "patch_directory_prefix": case["patch_directory_prefix"],
            "trigger_tests_path": str(trigger_file.relative_to(PROJECT_ROOT))
            if trigger_file.is_relative_to(PROJECT_ROOT)
            else str(trigger_file),
        },
        "defect_evidence": {
            "fixed_commit_message": fixed_msg,
            "java_files_changed": int(case["java_files_changed"]),
            "patch_lines_added": lines_added,
            "patch_lines_removed": lines_removed,
            "changed_method_ids": case["changed_method_ids"],
            "impacted_method_ids": case["impacted_method_ids"],
            "relevant_edges_resolved": int(case["relevant_edges_resolved"]),
            "relevant_edges_heuristic": int(case["relevant_edges_heuristic"]),
            "trigger_tests_count": len(trigger_tests),
            "trigger_tests": trigger_tests,
        },
        "paths": {
            "case_dir": case["case_dir"],
            "dry_run_output_dir": case["output_dir"],
        },
    }


def render_dataset_markdown(dataset: dict[str, Any]) -> str:
    funnel = dataset["eligibility_funnel"]
    counts = dataset["counts"]
    lines = [
        "# ImpactReview — Dataset Experimental Oficial (50 Casos Defects4J)",
        "",
        f"- **Defects4J revision:** `{dataset['defects4j_revision']}`",
        f"- **Amostragem aleatória reproduzível:** `n = {dataset['sample_size']}` de `{funnel['eligible_cases']}` elegíveis (`seed = {dataset['sampling_seed']}`)",
        f"- **Casos excluídos aleatoriamente ({len(dataset['randomly_excluded_case_ids'])}):** "
        + ", ".join(f"`{cid}`" for cid in dataset["randomly_excluded_case_ids"]),
        f"- **Gerado em (UTC):** `{dataset['generated_at_utc']}`",
        "",
        "## 1. Funil de Elegibilidade (*a priori*)",
        "",
        f"- População total analisada (4 projetos 100% `src/main/java`): **{funnel['total_active_bugs']}**",
        f"- Dry-run bem-sucedido: **{funnel['dry_run_ok']}**",
        f"- Excluídos por `changed_methods == 0`: **{funnel['excluded_zero_changed_methods']}**",
        f"- Excluídos por `impacted_callers == 0`: **{funnel['excluded_zero_callers']}**",
        f"- Elegíveis (`changed >= 1` e `callers >= 1`): **{funnel['eligible_cases']}**",
        f"- Amostra final fixada (`seed = {dataset['sampling_seed']}`): **{dataset['sample_size']}**",
        "",
        "## 2. Distribuição Principal — Densidade de Chamadores (`caller_density`)",
        "",
        "| Estrato (`caller_density`) | Faixa | Casos | % | Projetos (`Time` / `Csv` / `Gson` / `JacksonCore`) |",
        "|---|---|---:|---:|---|",
    ]

    for tier in DENSITY_ORDER:
        tier_cases = [c for c in dataset["cases"] if c["stratification"]["caller_density"] == tier]
        by_p = Counter(c["project"] for c in tier_cases)
        pct = (100.0 * len(tier_cases) / dataset["sample_size"]) if dataset["sample_size"] else 0.0
        breakdown = f"{by_p['Time']} / {by_p['Csv']} / {by_p['Gson']} / {by_p['JacksonCore']}"
        lines.append(f"| `{tier}` | {DENSITY_LABELS[tier]} | **{len(tier_cases)}** | {pct:.1f}% | {breakdown} |")

    lines.extend(
        [
            "",
            "## 3. Distribuições Secundárias",
            "",
            "- **Por Projeto:** " + ", ".join(f"`{k}`: {v}" for k, v in sorted(counts["by_project"].items())),
            "- **Por Tipo de Patch:** "
            + ", ".join(f"`{k}`: {v}" for k, v in sorted(counts["by_patch_change_type"].items())),
            "- **Por Escopo de Arquivos:** "
            + ", ".join(f"`{k}`: {v}" for k, v in sorted(counts["by_file_scope"].items())),
            "- **Por Sintoma no `trigger_test`:** "
            + ", ".join(f"`{k}`: {v}" for k, v in sorted(counts["by_trigger_symptom"].items())),
            "",
            "## 4. Casos Agrupados por Densidade de Chamadores",
            "",
        ]
    )

    for tier in DENSITY_ORDER:
        tier_cases = [c for c in dataset["cases"] if c["stratification"]["caller_density"] == tier]
        lines.extend(
            [
                f"### {DENSITY_LABELS[tier]} — {len(tier_cases)} casos",
                "",
                "| Caso | Projeto | Chamadores | Tipo Patch | Arquivos | Sintoma (`trigger_test`) | Testes Trigger |",
                "|---|---|---:|---|---:|---|---:|",
            ]
        )
        for c in tier_cases:
            st = c["stratification"]
            ev = c["defect_evidence"]
            lines.append(
                f"| `{c['case_id']}` | {c['project']} | {st['impacted_callers_count']} | "
                f"`{st['patch_change_type']}` | {ev['java_files_changed']} | "
                f"`{st['trigger_symptom']}` | {ev['trigger_tests_count']} |"
            )
        lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fixa a amostra de 50 casos Defects4J estratificados por densidade de chamadores e gera oraculos."
    )
    parser.add_argument("--sample-size", type=int, default=50, help="Tamanho da amostra final (padrao: 50).")
    parser.add_argument("--seed", type=int, default=42, help="Semente aleatoria fixa para reprodutibilidade (padrao: 42).")
    parser.add_argument("--defects4j-dir", type=Path, default=DEFAULT_DEFECTS4J_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest", action="append", dest="manifests", type=Path)
    args = parser.parse_args(argv)

    manifest_paths = args.manifests or DEFAULT_MANIFESTS
    all_cases: list[dict[str, Any]] = []
    defects4j_revs: set[str] = set()

    for path in manifest_paths:
        if not path.is_file():
            print(f"[ERRO] Manifesto nao encontrado: {path}", file=sys.stderr)
            return 1
        data = json.loads(path.read_text(encoding="utf-8"))
        defects4j_revs.add(data.get("defects4j_revision", "unknown"))
        all_cases.extend(data.get("cases", []))

    all_cases.sort(key=lambda c: (c["project"], int(c["bug_id"])))
    dry_run_ok = [c for c in all_cases if c.get("dry_run_status") == "ok"]
    zero_changed = [c for c in dry_run_ok if int(c.get("changed_methods_count", 0)) == 0]
    zero_callers = [
        c
        for c in dry_run_ok
        if int(c.get("changed_methods_count", 0)) >= 1 and int(c.get("impacted_methods_count", 0)) == 0
    ]
    eligible = [
        c
        for c in dry_run_ok
        if int(c.get("changed_methods_count", 0)) >= 1 and int(c.get("impacted_methods_count", 0)) >= 1
    ]

    if args.sample_size > len(eligible):
        print(f"[ERRO] sample-size ({args.sample_size}) > elegiveis ({len(eligible)}).", file=sys.stderr)
        return 1

    rng = random.Random(args.seed)
    n_exclude = len(eligible) - args.sample_size
    excluded_indices = set(rng.sample(range(len(eligible)), n_exclude))
    excluded_cases = [eligible[i] for i in sorted(excluded_indices)]
    selected_cases = [c for i, c in enumerate(eligible) if i not in excluded_indices]

    output_dir = args.output_dir.resolve()
    oracles_dir = output_dir / "oracles"
    oracles_dir.mkdir(parents=True, exist_ok=True)

    oracles: list[dict[str, Any]] = []
    for case in selected_cases:
        oracle = build_oracle(case, args.defects4j_dir.resolve())
        oracles.append(oracle)
        (oracles_dir / f"{oracle['case_id']}.json").write_text(
            json.dumps(oracle, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    counts = {
        "by_caller_density": dict(Counter(o["stratification"]["caller_density"] for o in oracles)),
        "by_project": dict(Counter(o["project"] for o in oracles)),
        "by_patch_change_type": dict(Counter(o["stratification"]["patch_change_type"] for o in oracles)),
        "by_file_scope": dict(Counter(o["stratification"]["file_scope"] for o in oracles)),
        "by_trigger_symptom": dict(Counter(o["stratification"]["trigger_symptom"] for o in oracles)),
    }

    dataset = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "defects4j_revision": sorted(defects4j_revs)[0] if len(defects4j_revs) == 1 else sorted(defects4j_revs),
        "sampling_seed": args.seed,
        "sample_size": len(oracles),
        "primary_stratification": "caller_density",
        "caller_density_bins": {
            "low": "1 caller",
            "medium": "2-5 callers",
            "high": "6-10 callers",
        },
        "eligibility_funnel": {
            "total_active_bugs": len(all_cases),
            "dry_run_ok": len(dry_run_ok),
            "excluded_zero_changed_methods": len(zero_changed),
            "excluded_zero_changed_case_ids": [c["case_id"] for c in zero_changed],
            "excluded_zero_callers": len(zero_callers),
            "eligible_cases": len(eligible),
        },
        "randomly_excluded_case_ids": [c["case_id"] for c in excluded_cases],
        "counts": counts,
        "cases": oracles,
    }

    dataset_json = output_dir / f"dataset-{args.sample_size}.json"
    dataset_md = output_dir / f"dataset-{args.sample_size}.md"
    dataset_json.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    dataset_md.write_text(render_dataset_markdown(dataset), encoding="utf-8")

    print(f"Dataset fixado em : {dataset_json}")
    print(f"Resumo gerado em  : {dataset_md}")
    print(f"Oraculos gerados  : {len(oracles)} arquivos em {oracles_dir}")
    print(f"Excluidos (seed={args.seed}): {dataset['randomly_excluded_case_ids']}")
    print("Densidade de chamadores:", counts["by_caller_density"])
    print("Sintomas trigger_test  :", counts["by_trigger_symptom"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
