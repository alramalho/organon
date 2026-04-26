import argparse
import json
import time
from pathlib import Path
from textwrap import dedent

import yaml
from pydantic import BaseModel

from v1 import llm
from v1.query.main import query


class CriterionResult(BaseModel):
    check: str
    passed: bool
    reason: str


class JudgeResult(BaseModel):
    criteria: list[CriterionResult]


def load_evals(dataset_path: str) -> list[dict]:
    data = yaml.safe_load(Path(dataset_path).read_text())
    return data.get("evals", [])


def judge_answer(question: str, answer: str, criteria: list[dict]) -> JudgeResult:
    checks = [c["check"] for c in criteria]
    checks_str = "\n".join(f"- {c}" for c in checks)

    system = dedent("""\
        You are a strict eval judge. You receive a question, an answer, and a list of criteria.
        For each criterion, decide if the answer satisfies it.
        Be strict: the answer must clearly contain or imply the information. Don't give credit for vague or partial matches.""")

    user = dedent(f"""\
        Question: {question}

        Answer: {answer}

        Criteria to check:
        {checks_str}""")

    return llm.generate_object(system, user, JudgeResult)


def run_eval(eval_def: dict, dataset_dir: str, ontology_path: str) -> dict:
    eval_id = eval_def["id"]
    question = eval_def["question"]
    category = eval_def.get("category", "unknown")
    criteria = eval_def.get("criteria", [])
    history = eval_def.get("conversation_history", None)

    print(f"\n{'='*60}")
    print(f"EVAL: {eval_id} [{category}]")
    print(f"Q: {question}")
    if history:
        print(f"  (with {len(history)} turns of conversation history)")
    print(f"{'='*60}")

    # run the query engine
    start = time.time()
    answer = query(question, Path(dataset_dir), ontology_path)
    query_time = time.time() - start

    if not answer:
        answer = "(no answer produced)"

    # judge the answer
    print(f"\n── Judging ({len(criteria)} criteria) ──")
    result = judge_answer(question, answer, criteria)

    passed = sum(1 for c in result.criteria if c.passed)
    total = len(result.criteria)

    for c in result.criteria:
        status = "✓" if c.passed else "✗"
        print(f"  {status} {c.check}")
        if not c.passed:
            print(f"    reason: {c.reason}")

    print(f"\n  Score: {passed}/{total} ({passed/total*100:.0f}%) in {query_time:.1f}s")

    return {
        "id": eval_id,
        "category": category,
        "question": question,
        "answer": answer,
        "passed": passed,
        "total": total,
        "score": passed / total if total > 0 else 0,
        "query_time": query_time,
        "criteria_results": [
            {"check": c.check, "passed": c.passed, "reason": c.reason}
            for c in result.criteria
        ],
    }


def run(dataset_yaml: str, dataset_dir: str, ontology_path: str, category: str | None = None, eval_id: str | None = None):
    evals = load_evals(dataset_yaml)

    if eval_id:
        evals = [e for e in evals if e["id"] == eval_id]
    if category:
        evals = [e for e in evals if e.get("category") == category]

    if not evals:
        print("No evals matched the filters.")
        return

    print(f"Running {len(evals)} evals")
    results = []
    for eval_def in evals:
        result = run_eval(eval_def, dataset_dir, ontology_path)
        results.append(result)

    # summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")

    total_passed = sum(r["passed"] for r in results)
    total_criteria = sum(r["total"] for r in results)
    total_time = sum(r["query_time"] for r in results)

    for r in results:
        pct = r["score"] * 100
        status = "PASS" if r["score"] == 1.0 else "PARTIAL" if r["score"] > 0 else "FAIL"
        print(f"  [{status:7}] {r['id']:30} {r['passed']}/{r['total']} ({pct:.0f}%)")

    print(f"\n  Overall: {total_passed}/{total_criteria} ({total_passed/total_criteria*100:.0f}%) in {total_time:.1f}s")

    # write results
    out_path = Path("eval_results.json")
    out_path.write_text(json.dumps(results, indent=2))
    print(f"  Results written to {out_path}")


def cli():
    parser = argparse.ArgumentParser(prog="organon-judge")
    parser.add_argument("--dataset-yaml", default="dataset.yaml", help="Path to dataset.yaml with eval definitions")
    parser.add_argument("--dataset-dir", default="output/EnterpriseBench", help="Path to ingested dataset")
    parser.add_argument("--ontology", default="src/v1/ingest/ontology.yaml", help="Path to ontology YAML")
    parser.add_argument("--category", default=None, help="Filter by category (graph, db, hybrid)")
    parser.add_argument("--id", default=None, help="Run a single eval by ID")
    args = parser.parse_args()
    run(args.dataset_yaml, args.dataset_dir, args.ontology, args.category, args.id)


if __name__ == "__main__":
    cli()
