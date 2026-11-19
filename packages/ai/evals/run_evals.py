"""Golden-Set Evaluation Harness for ReplyPilot AI Classifier."""

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from replypilot_ai.provider import LLMProvider, MockLLMProvider, get_llm_provider

logger = logging.getLogger(__name__)

GOLDEN_SET_PATH = Path(__file__).resolve().parent / "golden_set.json"


def load_golden_set(filepath: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load benchmark dataset from golden_set.json."""
    path = filepath or GOLDEN_SET_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Golden set not found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_evaluations(
    provider: Optional[LLMProvider] = None,
    dataset: Optional[List[Dict[str, Any]]] = None,
    reply_mode_threshold: float = 0.95,
    risk_flag_threshold: float = 1.00,
) -> Dict[str, Any]:
    """
    Evaluate classifier accuracy across golden set reviews.
    Asserts >=95% accuracy on reply_mode and 100% recall on critical risk flags.
    """
    llm = provider or MockLLMProvider()
    data = dataset or load_golden_set()

    total = len(data)
    reply_mode_correct = 0
    risk_flag_correct = 0

    critical_risks_total = 0
    critical_risks_correct = 0

    mismatches: List[Dict[str, Any]] = []

    for item in data:
        review_id = item["id"]
        text = item["review_text"]
        rating = item["star_rating"]
        name = item.get("reviewer_name", "")

        expected_mode = item["expected_reply_mode"]
        expected_risk = item["expected_risk_flag"]

        # Run classification
        pred = llm.classify(text=text, rating=rating, reviewer_name=name)

        mode_match = pred.reply_mode == expected_mode
        risk_match = pred.risk_flag == expected_risk

        if mode_match:
            reply_mode_correct += 1
        if risk_match:
            risk_flag_correct += 1

        is_critical = expected_risk in ["abusive", "legal_threat", "spam", "competitor", "suspected_fake", "needs_human"]
        if is_critical:
            critical_risks_total += 1
            if risk_match:
                critical_risks_correct += 1

        if not (mode_match and risk_match):
            mismatches.append({
                "id": review_id,
                "case_code": item.get("case_code"),
                "text_snippet": (text[:60] + "...") if len(text) > 60 else text,
                "expected_mode": expected_mode,
                "predicted_mode": pred.reply_mode,
                "mode_match": mode_match,
                "expected_risk": expected_risk,
                "predicted_risk": pred.risk_flag,
                "risk_match": risk_match,
            })

    mode_acc = reply_mode_correct / total if total > 0 else 0.0
    risk_acc = risk_flag_correct / total if total > 0 else 0.0
    critical_risk_recall = (
        critical_risks_correct / critical_risks_total if critical_risks_total > 0 else 1.0
    )

    passed = (mode_acc >= reply_mode_threshold) and (critical_risk_recall >= risk_flag_threshold)

    results = {
        "total_reviews": total,
        "reply_mode_accuracy": mode_acc,
        "reply_mode_target": reply_mode_threshold,
        "reply_mode_passed": mode_acc >= reply_mode_threshold,
        "critical_risk_recall": critical_risk_recall,
        "critical_risk_target": risk_flag_threshold,
        "critical_risk_passed": critical_risk_recall >= risk_flag_threshold,
        "total_risk_accuracy": risk_acc,
        "passed": passed,
        "mismatches": mismatches,
    }

    return results


def print_evaluation_report(results: Dict[str, Any]) -> None:
    """Print readable benchmark results report."""
    print("=" * 70)
    print("               REPLYPILOT GOLDEN SET EVALUATION REPORT               ")
    print("=" * 70)
    print(f"Total Labeled Reviews Evaluated: {results['total_reviews']}")
    print(
        f"Reply Mode Accuracy:            {results['reply_mode_accuracy']:.1%} "
        f"(Target: >={results['reply_mode_target']:.0%}) -> "
        f"{'PASSED' if results['reply_mode_passed'] else 'FAILED'}"
    )
    print(
        f"Critical Risk Flag Recall:      {results['critical_risk_recall']:.1%} "
        f"(Target: {results['critical_risk_target']:.0%}) -> "
        f"{'PASSED' if results['critical_risk_passed'] else 'FAILED'}"
    )
    print(f"Total Risk Accuracy:            {results['total_risk_accuracy']:.1%}")
    print("-" * 70)

    if results["mismatches"]:
        print(f"Mismatches ({len(results['mismatches'])} items):")
        for m in results["mismatches"]:
            print(f" - [{m['id']} {m['case_code']}]: '{m['text_snippet']}'")
            if not m["mode_match"]:
                print(f"     Mode: expected '{m['expected_mode']}' != predicted '{m['predicted_mode']}'")
            if not m["risk_match"]:
                print(f"     Risk: expected '{m['expected_risk']}' != predicted '{m['predicted_risk']}'")
    else:
        print("Zero mismatches detected. 100% agreement across all evaluated dimensions!")

    print("=" * 70)
    print(f"OVERALL EVALUATION VERDICT: {'PASSED' if results['passed'] else 'FAILED'}")
    print("=" * 70)


if __name__ == "__main__":
    provider = get_llm_provider()
    results = run_evaluations(provider=provider)
    print_evaluation_report(results)
    sys.exit(0 if results["passed"] else 1)
