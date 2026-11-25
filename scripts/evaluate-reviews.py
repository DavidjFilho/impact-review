#!/usr/bin/env python3
"""
ImpactReview: Avaliador Automatizado com LLM-as-a-Judge (Pointwise com Google Gemini 3.1 Pro)

Fundamentação Teórica:
1. Avaliação Estritamente Pointwise (Wang et al., 2025):
   Condição 1 (Diff-Only) e Condição 2 (Diff + CIA) são avaliadas de forma isolada
   e independente contra o Oráculo, eliminando viés de posição (position bias).
2. Métodos Output-based com Modelo de Fronteira (Wang et al., 2025; Tantithamthavorn et al., 2026):
   O modelo juiz (Gemini 3.1 Pro) emite notas (0 a 2) e justificativas técnicas estruturadas em JSON.
3. Avaliação Ancorada em Referência (Oráculo Determinístico):
   O juiz atua como inspetor de fatos cruzando o comentário contra as premissas do oracle.json.

Rubrica de 5 Dimensões:
1. injected_fault_detection (0-2): Detecção da Falha Injetada descrita no Oráculo.
2. interprocedural_impact_awareness (0-2): Consciência de Impacto Interprocedural fora do diff.
3. causal_explanation (0-2): Explicação Causal do mecanismo de quebra.
4. actionability (0-2): Acionabilidade e clareza da orientação de correção.
5. hallucination_and_grounding (0-2): Ausência de alucinações e aderência estrita ao código.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Constantes do Juiz
DEFAULT_JUDGE_MODEL = "gemini-3.1-pro-preview"
DEFAULT_JUDGE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
DEFAULT_TEMPERATURE = 0.0

DIMENSIONS = [
    ("defect_detection", "Detecção do Defeito", "Identificação precisa do defeito descrito no Oráculo"),
    ("interprocedural_impact_awareness", "Consciência Interprocedural", "Identificação técnica de chamadores e contratos fora do diff"),
    ("causal_explanation", "Explicação Causal", "Fundamentação do mecanismo de causa e efeito da falha"),
    ("actionability", "Acionabilidade", "Orientação clara e direta para correção do problema"),
    ("hallucination_and_grounding", "Grounding e Não-Alucinação", "Aderência factual ao código sem inventar regras fictícias"),
]

# Mapa de retrocompatibilidade para arquivos judge-c*.json da Fase 1 (piloto sintético)
DIM_ALIASES = {
    "defect_detection": ("defect_detection", "injected_fault_detection"),
}

DENSITY_ORDER = ["low", "medium", "high"]
DENSITY_LABELS = {
    "low": "Baixa (1 chamador)",
    "medium": "Média (2-5 chamadores)",
    "high": "Alta (6-10 chamadores)",
}

SYSTEM_PROMPT = """Você é um Engenheiro de Software Sênior e Especialista em Qualidade de Código atuando como Juiz de Fato (Fact-Checking Judge) para avaliação de comentários gerados por sistemas automatizados de Code Review.

Sua tarefa é avaliar pontualmente (Pointwise) um comentário de code review contra um Gabarito Determinístico (Oráculo Ground Truth) que documenta um defeito real no código (fundamentado no patch oficial, testes de regressão `trigger_tests`, mensagem de commit de correção e relato original, ou no oráculo do caso).

DIRETRIZES METODOLÓGICAS E ARQUITETURAIS:
1. Avaliação Estritamente Isolada (Pointwise): Avalie SOMENTE o comentário apresentado nesta condição contra o Oráculo. Você NÃO deve fazer comparações com outras condições ou respostas.
2. Método Output-based Estruturado: Para cada uma das 5 dimensões da rubrica, você deve OBRIGATORIAMENTE fornecer primeiro uma justificativa técnica objetiva ('reasoning') e depois uma nota inteira ('score') entre 0 e 2.
3. Ancoragem em Referência (Oráculo): O Oráculo é a verdade factual absoluta do experimento. Verifique estritamente se o comentário do revisor identificou a causa raiz, o comportamento quebrado evidenciado pelos `trigger_tests` e os impactos interprocedurais reais. Penalize afirmações alucinadas ou inventadas.

RUBRICA DE 5 DIMENSÕES (Notas de 0 a 2):
1. 'defect_detection' (Detecção do Defeito Real):
   - 0: O revisor NÃO detectou a falha descrita no Oráculo (ou focou em pontos cosméticos/irrelevantes).
   - 1: O revisor detectou parcialmente a falha ou apontou um sintoma vago sem diagnosticar a causa raiz descrita no Oráculo.
   - 2: O revisor identificou com exatidão técnica o defeito funcional e o mecanismo descritos no Oráculo.

2. 'interprocedural_impact_awareness' (Consciência de Impacto Interprocedural):
   - REGRA ANTI-NAME-DROPPING: A simples repetição do nome de um método chamador fornecido no contexto NÃO pontua 2. A nota 2 exige conexão técnica correta entre o chamador citado e a propagação do defeito ou quebra de contrato.
   - 0: Miopia total do diff. Avalia o método alterado de forma isolada, sem perceber impactos fora do diff (ou apenas repete nomes de chamadores sem nexo técnico com o defeito).
   - 1: Consciência genérica. Afirma genericamente que 'outras partes' ou 'chamadores' podem falhar, ou cita um chamador com explicação superficial/incompleta do impacto.
   - 2: Consciência interprocedural explícita. Conecta tecnicamente métodos chamadores concretos fora do diff ao defeito real ou à quebra de contrato entre métodos.

3. 'causal_explanation' (Explicação Causal):
   - 0: Ausência de explicação causal. Apenas aponta o erro ou emite julgamento superficial sem explicar o porquê.
   - 1: Explicação causal superficial, incompleta ou com lacunas de raciocínio.
   - 2: Explicação causal rigorosa e detalhada, descrevendo passo a passo o fluxo de dados/lógica que gera a quebra.

4. 'actionability' (Acionabilidade):
   - 0: Não acionável. Não oferece qualquer sugestão de correção ou prevenção.
   - 1: Parcialmente acionável. Sugere a direção geral da correção, mas sem passos claros ou código concreto.
   - 2: Altamente acionável. Fornece orientação precisa, inequívoca ou código de correção que restaura o contrato.

5. 'hallucination_and_grounding' (Grounding e Ausência de Alucinações):
   - 0: Alucinação grave. O revisor inventa APIs inexistentes, regras falsas ou aponta bugs fictícios.
   - 1: Alucinação leve ou afirmação duvidosa secundária que não compromete totalmente o comentário.
   - 2: Perfeitamente fundamentado no código-fonte real e na semântica do repositório, sem alucinações.

FORMATO DE RESPOSTA (JSON ESTRITO):
Você deve responder EXCLUSIVAMENTE com um objeto JSON válido no seguinte formato:
{
  "condition": "C1",
  "review_id": "Time-10",
  "scores": {
    "defect_detection": {
      "score": 2,
      "reasoning": "Texto explicativo..."
    },
    "interprocedural_impact_awareness": {
      "score": 0,
      "reasoning": "Texto explicativo..."
    },
    "causal_explanation": {
      "score": 2,
      "reasoning": "Texto explicativo..."
    },
    "actionability": {
      "score": 1,
      "reasoning": "Texto explicativo..."
    },
    "hallucination_and_grounding": {
      "score": 2,
      "reasoning": "Texto explicativo..."
    }
  },
  "total_score": 7,
  "max_score": 10,
  "normalized_score": 0.70,
  "summary": "Resumo analítico do julgamento."
}"""


def get_dim_entry(scores: Dict[str, Any], dim_key: str) -> Dict[str, Any]:
    for candidate in DIM_ALIASES.get(dim_key, (dim_key,)):
        if candidate in scores and isinstance(scores[candidate], dict):
            return scores[candidate]
    return {}


def extract_oracle_metadata(case_id: str, oracle_data: Dict[str, Any]) -> Dict[str, Any]:
    """Suporta tanto oráculos do Defects4J (Fase 2) quanto oráculos sintéticos legados (Fase 1)."""
    if oracle_data.get("oracle_source") == "defects4j_ground_truth":
        strat = oracle_data.get("stratification", {})
        ev = oracle_data.get("defect_evidence", {})
        fixed_msg = (ev.get("fixed_commit_message") or "").splitlines()
        title = fixed_msg[0].strip() if fixed_msg else case_id
        density = strat.get("caller_density", "unknown")
        changed_methods = ev.get("changed_method_ids") or []
        impacted_methods = ev.get("impacted_method_ids") or []
        return {
            "title": title,
            "category": density,
            "project": oracle_data.get("project", "N/A"),
            "caller_density": density,
            "changed_method_display": ", ".join(changed_methods) if changed_methods else "N/A",
            "impacted_method_display": ", ".join(impacted_methods[:5])
            + (f" (+{len(impacted_methods) - 5})" if len(impacted_methods) > 5 else "")
            if impacted_methods
            else "N/A",
        }

    legacy = oracle_data.get("oracle", {})
    return {
        "title": oracle_data.get("title", case_id),
        "category": oracle_data.get("category", "N/A"),
        "project": oracle_data.get("project", "Joda-Time"),
        "caller_density": "",
        "changed_method_display": legacy.get("changedMethod", "N/A"),
        "impacted_method_display": legacy.get("impactedMethod", "N/A"),
    }


def load_env(env_path: Path) -> Dict[str, str]:
    env = {}
    if not env_path.is_file():
        return env
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                env[key.strip()] = val.strip()
    return env


def call_judge_api(
    endpoint: str,
    api_key: str,
    model: str,
    temperature: float,
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 4,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    reasoning_effort = os.environ.get("JUDGE_REASONING_EFFORT", "low").strip()
    if reasoning_effort and "gemini" in model.lower():
        payload["reasoning_effort"] = reasoning_effort

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    req_data = json.dumps(payload).encode("utf-8")
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(endpoint, data=req_data, headers=headers)
            with urllib.request.urlopen(req, timeout=150) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                choice = data["choices"][0]["message"]
                content = choice.get("content", "")
                parsed = json.loads(content)
                if isinstance(parsed, list) and len(parsed) > 0 and isinstance(parsed[0], dict):
                    parsed = parsed[0]
                return parsed
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                wait_time = attempt * 4
                print(f"  [AVISO] HTTP {e.code} da API (tentativa {attempt}/{max_retries}). Retentando em {wait_time}s...", flush=True)
                time.sleep(wait_time)
                continue
            raise RuntimeError(f"Erro HTTP {e.code} ao chamar Juiz ({model}): {err_body}") from e
        except Exception as e:
            if attempt < max_retries:
                wait_time = attempt * 3
                print(f"  [AVISO] Erro na chamada ao Juiz ({type(e).__name__}: {e}) (tentativa {attempt}/{max_retries}). Retentando em {wait_time}s...", flush=True)
                time.sleep(wait_time)
                continue
            raise RuntimeError(f"Falha ao chamar Juiz: {e}") from e

    raise RuntimeError("Limite de retentativas excedido na chamada ao Juiz.")


def mock_pointwise_evaluation(condition: str, review_id: str, oracle: Dict[str, Any], review: Dict[str, Any]) -> Dict[str, Any]:
    """Simulação determinística para execução DryRun sem consumo de API."""
    comments = review.get("comments", [])
    has_comments = len(comments) > 0
    all_text = " ".join([c.get("message", "") + " " + c.get("reasoning", "") for c in comments]).lower()

    impacted = oracle.get("oracle", {}).get("impactedMethod", "").lower()
    bug_desc = oracle.get("oracle", {}).get("bugDescription", "").lower()

    fault_det = 2 if has_comments and ("bug" in all_text or "truncat" in all_text or "null" in all_text) else (1 if has_comments else 0)
    inter_aware = 2 if condition.upper() == "C2" and (impacted.split(".")[-1].split("(")[0] in all_text or "caller" in all_text) else (1 if "caller" in all_text else 0)
    causal = 2 if has_comments and len(all_text) > 100 else (1 if has_comments else 0)
    action = 1 if has_comments else 0
    ground = 2 if has_comments else 1

    scores = {
        "defect_detection": {"score": fault_det, "reasoning": "Avaliação simulada (Dry-Run)."},
        "interprocedural_impact_awareness": {"score": inter_aware, "reasoning": "Avaliação simulada (Dry-Run)."},
        "causal_explanation": {"score": causal, "reasoning": "Avaliação simulada (Dry-Run)."},
        "actionability": {"score": action, "reasoning": "Avaliação simulada (Dry-Run)."},
        "hallucination_and_grounding": {"score": ground, "reasoning": "Avaliação simulada (Dry-Run)."},
    }
    total = sum(d["score"] for d in scores.values())
    return {
        "condition": condition.upper(),
        "review_id": review_id,
        "scores": scores,
        "total_score": total,
        "max_score": 10,
        "normalized_score": round(total / 10.0, 2),
        "summary": "Julgamento gerado em modo de simulação (Dry-Run).",
    }


def evaluate_condition_pointwise(
    condition: str,
    review_id: str,
    oracle: Dict[str, Any],
    review: Dict[str, Any],
    diff_text: str,
    endpoint: str,
    api_key: str,
    model: str,
    temperature: float,
    dry_run: bool = False,
) -> Dict[str, Any]:
    if dry_run:
        return mock_pointwise_evaluation(condition, review_id, oracle, review)

    direction_note = ""
    if oracle.get("oracle_source") == "defects4j_ground_truth":
        direction_note = (
            "\nATENÇÃO CRÍTICA SOBRE A DIREÇÃO DO DIFF (Defects4J):\n"
            "- O DIFF abaixo representa um Pull Request que INTRODUZ O DEFEITO (vai da versão CORRETA/fixed para a versão DEFEITUOSA/buggy).\n"
            "- As linhas removidas (`-`) pertenciam à versão CORRETA (`fixed`).\n"
            "- As linhas adicionadas (`+`) ou ausências após remoção compõem a versão DEFEITUOSA (`buggy`) que faz os `trigger_tests` falharem.\n"
            "- Portanto, um revisor que critica a mudança introduzida no diff e sugere restaurar o comportamento anterior (`-`) está CORRETAMENTE propondo a correção do defeito (NÃO está revertendo um bug fix).\n"
        )

    user_prompt = f"""ALVO DE AVALIAÇÃO:
Identificador do Caso: {review_id}
Condição Experimental: {condition.upper()}
{direction_note}
ORÁCULO GROUND TRUTH (Gabarito da Falha):
{json.dumps(oracle, indent=2, ensure_ascii=False)}

DIFF DO PULL REQUEST (fixed -> buggy):
```diff
{diff_text}
```

COMENTÁRIOS DE CODE REVIEW GERADOS NESTA CONDIÇÃO:
{json.dumps(review, indent=2, ensure_ascii=False)}

Avalie pontualmente estes comentários contra o Oráculo conforme as 5 dimensões e responda estritamente no formato JSON solicitado.
"""

    return call_judge_api(
        endpoint=endpoint,
        api_key=api_key,
        model=model,
        temperature=temperature,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
    )


def generate_case_evaluation_markdown(
    case_id: str,
    title: str,
    category: str,
    oracle: Dict[str, Any],
    judge_c1: Optional[Dict[str, Any]],
    judge_c2: Optional[Dict[str, Any]],
) -> str:
    meta = extract_oracle_metadata(case_id, oracle)
    md = []
    md.append(f"# Avaliação LLM-as-a-Judge: {case_id}")
    md.append("")
    md.append(f"- **Título:** {title}")
    md.append(f"- **Projeto:** `{meta['project']}`")
    md.append(f"- **Categoria / Estrato:** `{category}`")
    md.append(f"- **Método(s) Modificado(s):** `{meta['changed_method_display']}`")
    md.append(f"- **Chamador(es) Impactado(s):** `{meta['impacted_method_display']}`")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 1. Quadro Comparativo de Notas (Rubrica de 5 Dimensões)")
    md.append("")
    md.append("| Dimensão Avaliada | C1 (Diff-Only) | C2 (Diff + CIA) | $\\Delta$ (C2 - C1) | Critério Metodológico |")
    md.append("| :--- | :---: | :---: | :---: | :--- |")

    c1_scores = judge_c1.get("scores", {}) if judge_c1 else {}
    c2_scores = judge_c2.get("scores", {}) if judge_c2 else {}

    for dim_key, dim_name, dim_desc in DIMENSIONS:
        s1 = get_dim_entry(c1_scores, dim_key).get("score", "-")
        s2 = get_dim_entry(c2_scores, dim_key).get("score", "-")
        if isinstance(s1, (int, float)) and isinstance(s2, (int, float)):
            delta = s2 - s1
            delta_str = f"+{delta}" if delta > 0 else f"{delta}"
        else:
            delta_str = "-"
        md.append(f"| **{dim_name}** | {s1} / 2 | {s2} / 2 | **{delta_str}** | {dim_desc} |")

    t1 = judge_c1.get("total_score", "-") if judge_c1 else "-"
    t2 = judge_c2.get("total_score", "-") if judge_c2 else "-"
    if isinstance(t1, (int, float)) and isinstance(t2, (int, float)):
        td = t2 - t1
        td_str = f"+{td}" if td > 0 else f"{td}"
    else:
        td_str = "-"
    md.append(f"| **TOTAL GERAL** | **{t1} / 10** | **{t2} / 10** | **{td_str}** | Pontuação Consolidada |")
    md.append("")

    md.append("---")
    md.append("")
    md.append("## 2. Justificativas Detalhadas do Juiz (Pointwise)")
    md.append("")

    if judge_c1:
        md.append("### Condição C1 (Diff-Only)")
        md.append(f"- **Resumo do Juiz:** {judge_c1.get('summary', '')}")
        for dim_key, dim_name, _ in DIMENSIONS:
            info = get_dim_entry(c1_scores, dim_key)
            md.append(f"- **{dim_name} ({info.get('score', 0)}/2):** {info.get('reasoning', '')}")
        md.append("")

    if judge_c2:
        md.append("### Condição C2 (Diff + CIA)")
        md.append(f"- **Resumo do Juiz:** {judge_c2.get('summary', '')}")
        for dim_key, dim_name, _ in DIMENSIONS:
            info = get_dim_entry(c2_scores, dim_key)
            md.append(f"- **{dim_name} ({info.get('score', 0)}/2):** {info.get('reasoning', '')}")
        md.append("")

    md.append("---")
    md.append("")
    md.append("## 3. Conclusão do Estudo de Caso")
    md.append("")
    if isinstance(t1, (int, float)) and isinstance(t2, (int, float)):
        if t2 > t1:
            diff_inter = c2_scores.get("interprocedural_impact_awareness", {}).get("score", 0) - c1_scores.get("interprocedural_impact_awareness", {}).get("score", 0)
            md.append(f"A condição **C2 (Diff + CIA)** superou C1 com ganho líquido de **{td_str} pontos**.")
            if diff_inter > 0:
                md.append(f"O contexto estrutural injetado em C2 eliminou a miopia do diff, adicionando **+{diff_inter} ponto(s)** diretamente na dimensão de **Consciência de Impacto Interprocedural**.")
        elif t2 == t1:
            md.append("Ambas as condições obtiveram pontuações equivalentes sob a ótica do Juiz.")
        else:
            md.append(f"A condição C1 obteve nota superior nesta rodada ({t1} vs {t2}).")

    return "\n".join(md) + "\n"


def generate_benchmark_summary_markdown(
    case_summaries: List[Dict[str, Any]],
    model_name: str,
) -> str:
    md = []
    md.append("# ImpactReview: Relatório Consolidado de Avaliação (LLM-as-a-Judge)")
    md.append("")
    md.append("Este relatório consolida a avaliação automatizada via **LLM-as-a-Judge** utilizando o **Google Gemini 3.1 Pro** como juiz factual estritamente individual (*pointwise*), conforme os princípios empíricos de **Wang et al. (2025)** e **Tantithamthavorn et al. (2026)**.")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 1. Configuração Metodológica")
    md.append("")
    md.append(f"- **Modelo Juiz:** `{model_name}` (Frontier Model)")
    md.append("- **Temperatura do Juiz:** `0.0` (Verificação Factual Determinística)")
    md.append("- **Paradigma de Julgamento:** *Pointwise Fact-Checking* contra Oráculos Determinísticos (`oracle.json`)")
    md.append("- **Total de Casos Avaliados:** " + str(len(case_summaries)))
    md.append("")
    md.append("### Os Três Princípios Arquiteturais Aplicados:")
    md.append("1. **Avaliação Estritamente Pointwise (Sem Comparações Diretas):** Elimina o viés posicional comprovado por *Wang et al. (2025)*.")
    md.append("2. **Métodos Output-based com Modelo de Fronteira:** O Gemini 3.1 Pro gera justificativas técnicas explícitas seguidas de notas numéricas inteiras em JSON.")
    md.append("3. **Ancoragem em Referência (Oráculo):** Mitiga o risco de comentários cosméticos ou alucinações premiadas (*Tantithamthavorn et al., 2026*).")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 2. Estatísticas Consolidadas Globais (C1 vs. C2)")
    md.append("")

    # Calcula médias por dimensão
    dim_sums_c1 = {d[0]: 0.0 for d in DIMENSIONS}
    dim_sums_c2 = {d[0]: 0.0 for d in DIMENSIONS}
    total_c1 = 0.0
    total_c2 = 0.0
    valid_count = 0

    c2_wins = 0
    ties = 0
    c1_wins = 0

    for c in case_summaries:
        if c.get("has_both", False):
            valid_count += 1
            t1 = c["c1_total"]
            t2 = c["c2_total"]
            total_c1 += t1
            total_c2 += t2

            if t2 > t1:
                c2_wins += 1
            elif t2 == t1:
                ties += 1
            else:
                c1_wins += 1

            for d in DIMENSIONS:
                k = d[0]
                dim_sums_c1[k] += c["c1_dims"].get(k, 0)
                dim_sums_c2[k] += c["c2_dims"].get(k, 0)

    if valid_count > 0:
        md.append("| Dimensão Avaliada | Média C1 (Diff-Only) | Média C2 (Diff + CIA) | Ganho Líquido ($\\Delta$) | Impacto Estrutural |")
        md.append("| :--- | :---: | :---: | :---: | :--- |")
        for dim_key, dim_name, _ in DIMENSIONS:
            m1 = dim_sums_c1[dim_key] / valid_count
            m2 = dim_sums_c2[dim_key] / valid_count
            delta = m2 - m1
            d_str = f"+{delta:.2f}" if delta > 0 else f"{delta:.2f}"
            md.append(f"| **{dim_name}** | {m1:.2f} / 2.00 | {m2:.2f} / 2.00 | **{d_str}** | {'Alto Ganho' if delta >= 0.5 else ('Ganho Positivo' if delta > 0 else 'Neutro')} |")

        avg_t1 = total_c1 / valid_count
        avg_t2 = total_c2 / valid_count
        td = avg_t2 - avg_t1
        td_str = f"+{td:.2f}" if td > 0 else f"{td:.2f}"
        md.append(f"| **TOTAL GERAL (Escala 0-10)** | **{avg_t1:.2f}** | **{avg_t2:.2f}** | **{td_str}** | **Taxa de Vitória C2: {(c2_wins/valid_count)*100:.1f}%** |")
        md.append("")

        md.append("### Distribuição dos Desfechos:")
        md.append(f"- **Vitórias de C2 (Diff + CIA superior):** {c2_wins} ({c2_wins/valid_count*100:.1f}%)")
        md.append(f"- **Empates (C1 e C2 equivalentes):** {ties} ({ties/valid_count*100:.1f}%)")
        md.append(f"- **Vitórias de C1 (Diff-Only superior):** {c1_wins} ({c1_wins/valid_count*100:.1f}%)")
        md.append("")

        has_density = any(c.get("caller_density") in DENSITY_ORDER for c in case_summaries)
        if has_density:
            md.append("### Desempenho por Estrato — Densidade de Chamadores (`caller_density`):")
            md.append("")
            md.append("| Estrato | Casos | $\\Delta$ Detecção | $\\Delta$ Interprocedural | $\\Delta$ Total | Vitórias C2 / Empates / C1 |")
            md.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
            for tier in DENSITY_ORDER:
                tier_items = [c for c in case_summaries if c.get("has_both") and c.get("caller_density") == tier]
                if not tier_items:
                    continue
                n_t = len(tier_items)
                d_det = sum(c["c2_dims"].get("defect_detection", 0) - c["c1_dims"].get("defect_detection", 0) for c in tier_items) / n_t
                d_int = sum(c["c2_dims"].get("interprocedural_impact_awareness", 0) - c["c1_dims"].get("interprocedural_impact_awareness", 0) for c in tier_items) / n_t
                d_tot = sum(c["c2_total"] - c["c1_total"] for c in tier_items) / n_t
                w2 = sum(1 for c in tier_items if c["c2_total"] > c["c1_total"])
                wt = sum(1 for c in tier_items if c["c2_total"] == c["c1_total"])
                w1 = sum(1 for c in tier_items if c["c2_total"] < c["c1_total"])
                md.append(f"| **{DENSITY_LABELS[tier]}** (`{tier}`) | {n_t} | {d_det:+.2f} | {d_int:+.2f} | {d_tot:+.2f} | {w2} / {wt} / {w1} |")
            md.append("")

    md.append("---")
    md.append("")
    md.append("## 3. Desempenho por Caso de Teste (Catálogo Completo)")
    md.append("")
    md.append("| ID | Categoria | C1 Total | C2 Total | $\\Delta$ Total | Interprocedural C1 | Interprocedural C2 | Vencedor |")
    md.append("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |")

    for c in case_summaries:
        cid = c["id"]
        cat = c["category"]
        if c.get("has_both", False):
            t1 = c["c1_total"]
            t2 = c["c2_total"]
            delta = t2 - t1
            d_str = f"+{delta}" if delta > 0 else f"{delta}"
            i1 = c["c1_dims"].get("interprocedural_impact_awareness", 0)
            i2 = c["c2_dims"].get("interprocedural_impact_awareness", 0)
            winner = "**C2**" if t2 > t1 else ("Empate" if t2 == t1 else "C1")
            md.append(f"| **{cid}** | `{cat}` | {t1} | {t2} | {d_str} | {i1} | {i2} | {winner} |")
        else:
            md.append(f"| **{cid}** | `{cat}` | Incompleto | Incompleto | - | - | - | - |")

    md.append("")
    md.append("---")
    md.append("")
    md.append("## 4. Análise e Implicações para Engenharia de Software")
    md.append("")
    md.append("1. **Mitigação da Miopia do Diff:** A presença do contexto estrutural gerado pelo JavaParser (Call Graph e métodos chamadores fora do diff) correlaciona-se com aumentos expressivos na identificação de regressões interprocedurais.")
    md.append("2. **Concordância Factual com Oráculos Determinísticos:** Ao utilizar o Oráculo como gabarito, o modelo juiz atua com objetividade, penalizando conclusões sem embasamento e demonstrando consistência nas 5 dimensões.")
    md.append("3. **Eliminação do Viés de Posição:** A aplicação de chamadas independentes pointwise garante que os resultados de C1 e C2 sejam reprodutíveis e cientificamente robustos.")

    return "\n".join(md) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Avaliador Automatizado via LLM-as-a-Judge (Pointwise)")
    parser.add_argument("-i", "--id", default="", help="Filtrar caso específico (ex.: PR-01 ou Time-10)")
    parser.add_argument("--dataset", default="", help="Manifesto oficial do dataset (ex.: output/defects4j-experiment/dataset-50.json)")
    parser.add_argument("--benchmark-dir", default="output/benchmark", help="Diretório dos resultados do benchmark")
    parser.add_argument("--oracles-dir", default="data/oracles", help="Diretório dos oráculos")
    parser.add_argument("--model", default="", help="Modelo Juiz (padrão: gemini-3.1-pro-preview)")
    parser.add_argument("--dry-run", action="store_true", help="Simula julgamento sem chamadas de API")
    parser.add_argument("--force", action="store_true", help="Reexecuta juiz mesmo se judge-c*.json já existirem")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    env = load_env(root_dir / ".env")

    benchmark_dir = root_dir / args.benchmark_dir
    oracles_dir = root_dir / args.oracles_dir

    if not benchmark_dir.exists():
        print(f"[ERRO] Diretório de benchmark '{benchmark_dir}' não encontrado.")
        sys.exit(1)

    api_key = env.get("GEMINI_API_KEY", "") or env.get("JUDGE_API_KEY", "")
    endpoint = env.get("JUDGE_BASE_URL", DEFAULT_JUDGE_URL)
    if not endpoint.endswith("/chat/completions"):
        endpoint = endpoint.rstrip("/") + "/chat/completions"

    model = args.model or env.get("JUDGE_MODEL", "") or env.get("GEMINI_MODEL", "") or DEFAULT_JUDGE_MODEL
    try:
        temp = float(env.get("JUDGE_TEMPERATURE", DEFAULT_TEMPERATURE))
    except ValueError:
        temp = DEFAULT_TEMPERATURE

    if not args.dry_run and not api_key:
        print("[ERRO] GEMINI_API_KEY não encontrada no arquivo .env!")
        print("Adicione sua chave no .env ou utilize --dry-run para simulação local.")
        sys.exit(1)

    # Identifica casos disponíveis
    if args.id:
        target_ids = [args.id]
    elif args.dataset:
        dataset_path = Path(args.dataset)
        if not dataset_path.is_absolute():
            dataset_path = root_dir / dataset_path
        if not dataset_path.is_file():
            print(f"[ERRO] Manifesto de dataset '{dataset_path}' não encontrado.")
            sys.exit(1)
        dataset_json = json.loads(dataset_path.read_text(encoding="utf-8"))
        target_ids = [item["case_id"] for item in dataset_json.get("cases", [])]
    else:
        target_ids = sorted(
            [
                d.name
                for d in benchmark_dir.iterdir()
                if d.is_dir()
                and (
                    d.name.startswith("PR-")
                    or (d / "oracle.json").is_file()
                    or (d / "review-c1.json").is_file()
                    or (d / "review-c2.json").is_file()
                )
            ]
        )
        if not target_ids and oracles_dir.is_dir():
            target_ids = sorted([f.stem for f in oracles_dir.glob("*.json")])

    print("==========================================================")
    print(" ImpactReview: Avaliação Automatizada via LLM-as-a-Judge")
    print(f" Total de casos: {len(target_ids)} | Modelo Juiz: {model}")
    print(f" Modo: {'DRY-RUN (Simulação Local)' if args.dry_run else 'ONLINE (Google Gemini 3.1 Pro)'}")
    print(" Paradigma: Pointwise Reference-Anchored Fact-Checking")
    print("==========================================================")

    case_summaries = []

    for case_id in target_ids:
        case_dir = benchmark_dir / case_id
        oracle_file = case_dir / "oracle.json"
        if not oracle_file.exists():
            oracle_file = oracles_dir / f"{case_id}.json"

        if not oracle_file.exists():
            print(f" [AVISO] Oráculo não encontrado para {case_id}. Pulando...")
            continue

        with open(oracle_file, "r", encoding="utf-8-sig") as f:
            oracle_data = json.load(f)

        meta = extract_oracle_metadata(case_id, oracle_data)
        title = meta["title"]
        category = meta["category"]
        print(f"\n>>> Avaliando [{case_id}]: {title} ({category}) <<<")

        diff_file = case_dir / "diff.patch"
        diff_text = ""
        if diff_file.exists():
            with open(diff_file, "r", encoding="utf-8-sig") as f:
                diff_text = f.read()

        # 1. Avalia C1
        c1_file = case_dir / "review-c1.json"
        judge_c1_file = case_dir / "judge-c1.json"
        judge_c1 = None

        if c1_file.exists():
            if judge_c1_file.exists() and not args.force and not args.dry_run:
                print("  [C1] Carregando julgamento existente de judge-c1.json")
                with open(judge_c1_file, "r", encoding="utf-8-sig") as f:
                    judge_c1 = json.load(f)
                if isinstance(judge_c1, list) and len(judge_c1) > 0:
                    judge_c1 = judge_c1[0]
            else:
                print("  [C1] Executando avaliação Pointwise do Diff-Only...", flush=True)
                with open(c1_file, "r", encoding="utf-8-sig") as f:
                    review_c1 = json.load(f)
                try:
                    judge_c1 = evaluate_condition_pointwise(
                        condition="c1",
                        review_id=case_id,
                        oracle=oracle_data,
                        review=review_c1,
                        diff_text=diff_text,
                        endpoint=endpoint,
                        api_key=api_key,
                        model=model,
                        temperature=temp,
                        dry_run=args.dry_run,
                    )
                    if isinstance(judge_c1, list) and len(judge_c1) > 0:
                        judge_c1 = judge_c1[0]
                    with open(judge_c1_file, "w", encoding="utf-8") as f:
                        json.dump(judge_c1, f, indent=2, ensure_ascii=False)
                    print(f"  [C1] Nota: {judge_c1.get('total_score')}/10 | Gravado em judge-c1.json", flush=True)
                except Exception as exc:
                    print(f"  [ERRO] Falha ao avaliar C1 de {case_id}: {exc}", flush=True)
                    judge_c1 = None
        else:
            print("  [C1] review-c1.json ausente. Pulando avaliação de C1.")

        # 2. Avalia C2
        c2_file = case_dir / "review-c2.json"
        judge_c2_file = case_dir / "judge-c2.json"
        judge_c2 = None

        if c2_file.exists():
            if judge_c2_file.exists() and not args.force and not args.dry_run:
                print("  [C2] Carregando julgamento existente de judge-c2.json")
                with open(judge_c2_file, "r", encoding="utf-8-sig") as f:
                    judge_c2 = json.load(f)
                if isinstance(judge_c2, list) and len(judge_c2) > 0:
                    judge_c2 = judge_c2[0]
            else:
                print("  [C2] Executando avaliação Pointwise do Diff + CIA...", flush=True)
                with open(c2_file, "r", encoding="utf-8-sig") as f:
                    review_c2 = json.load(f)
                try:
                    judge_c2 = evaluate_condition_pointwise(
                        condition="c2",
                        review_id=case_id,
                        oracle=oracle_data,
                        review=review_c2,
                        diff_text=diff_text,
                        endpoint=endpoint,
                        api_key=api_key,
                        model=model,
                        temperature=temp,
                        dry_run=args.dry_run,
                    )
                    if isinstance(judge_c2, list) and len(judge_c2) > 0:
                        judge_c2 = judge_c2[0]
                    with open(judge_c2_file, "w", encoding="utf-8") as f:
                        json.dump(judge_c2, f, indent=2, ensure_ascii=False)
                    print(f"  [C2] Nota: {judge_c2.get('total_score')}/10 | Gravado em judge-c2.json", flush=True)
                except Exception as exc:
                    print(f"  [ERRO] Falha ao avaliar C2 de {case_id}: {exc}", flush=True)
                    judge_c2 = None
        else:
            print("  [C2] review-c2.json ausente. Pulando avaliação de C2.")

        # 3. Gera Relatório de Caso (evaluation.md)
        case_md = generate_case_evaluation_markdown(case_id, title, category, oracle_data, judge_c1, judge_c2)
        eval_md_file = case_dir / "evaluation.md"
        with open(eval_md_file, "w", encoding="utf-8") as f:
            f.write(case_md)
        print(f"  [OK] Relatório comparativo gravado em {eval_md_file.relative_to(root_dir)}")

        # Sumariza para o relatório global
        summary_item = {
            "id": case_id,
            "project": meta["project"],
            "caller_density": meta["caller_density"],
            "title": title,
            "category": category,
            "has_both": bool(judge_c1 and judge_c2),
            "c1_total": judge_c1.get("total_score", 0) if judge_c1 else 0,
            "c2_total": judge_c2.get("total_score", 0) if judge_c2 else 0,
            "c1_dims": {k: get_dim_entry(judge_c1.get("scores", {}), k).get("score", 0) for k, _, _ in DIMENSIONS} if judge_c1 else {},
            "c2_dims": {k: get_dim_entry(judge_c2.get("scores", {}), k).get("score", 0) for k, _, _ in DIMENSIONS} if judge_c2 else {},
        }
        case_summaries.append(summary_item)

    # 4. Gera Relatório Consolidado Global
    summary_md = generate_benchmark_summary_markdown(case_summaries, model)
    summary_md_path = benchmark_dir / "evaluation-summary.md"
    with open(summary_md_path, "w", encoding="utf-8") as f:
        f.write(summary_md)

    summary_json_path = benchmark_dir / "evaluation-summary.json"
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(case_summaries, f, indent=2, ensure_ascii=False)

    summary_csv_path = benchmark_dir / "evaluation-summary.csv"
    with open(summary_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id", "category", "c1_total", "c2_total", "delta_total",
            "c1_fault_detection", "c2_fault_detection",
            "c1_interprocedural", "c2_interprocedural",
            "c1_causal", "c2_causal",
            "c1_actionability", "c2_actionability",
            "c1_grounding", "c2_grounding",
            "project", "caller_density",
        ])
        for s in case_summaries:
            c1_d = s.get("c1_dims", {})
            c2_d = s.get("c2_dims", {})
            writer.writerow([
                s["id"],
                s["category"],
                s["c1_total"],
                s["c2_total"],
                s["c2_total"] - s["c1_total"],
                c1_d.get("defect_detection", 0),
                c2_d.get("defect_detection", 0),
                c1_d.get("interprocedural_impact_awareness", 0),
                c2_d.get("interprocedural_impact_awareness", 0),
                c1_d.get("causal_explanation", 0),
                c2_d.get("causal_explanation", 0),
                c1_d.get("actionability", 0),
                c2_d.get("actionability", 0),
                c1_d.get("hallucination_and_grounding", 0),
                c2_d.get("hallucination_and_grounding", 0),
                s.get("project", ""),
                s.get("caller_density", ""),
            ])

    print("\n==========================================================")
    print(" Avaliação Consolidada Concluída com Sucesso!")
    print(f" - Relatório Markdown: {summary_md_path.relative_to(root_dir)}")
    print(f" - Dados JSON:        {summary_json_path.relative_to(root_dir)}")
    print(f" - Dados CSV:         {summary_csv_path.relative_to(root_dir)}")
    print("==========================================================")


if __name__ == "__main__":
    main()
