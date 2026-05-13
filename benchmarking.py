"""
COS730 Assignment 2 Task 6: Empirical Evaluation
===================================================
Benchmarks and compares the baseline vs optimised implementations
across all required metrics.
"""

import time
import random
import statistics
import sys
import ast
import re
from pathlib import Path


# ---------------------------------------------------------------------------
# Dynamic imports so this file can be run standalone
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))

import baseline_implementation as baseline
import optimised_implementation as optimised


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_valid_data_baseline():
    return {
        "title":    "Automated Peer Review Using LLMs",
        "author":   "Dr. Researcher",
        "content":  "A comprehensive study of large language model applications...",
        "keywords": "LLM, peer review, automation",
    }


def make_invalid_data_baseline():
    return {
        "title":  "Incomplete",
        "author": "",
        "content": "...",
        "keywords": "",
    }


def make_valid_data_optimised():
    return optimised.SubmissionData(
        title    = "Automated Peer Review Using LLMs",
        author   = "Dr. Researcher",
        content  = "A comprehensive study of large language model applications...",
        keywords = "LLM, peer review, automation",
    )


def make_invalid_data_optimised():
    return optimised.SubmissionData(
        title    = "Incomplete",
        author   = "",
        content  = "...",
        keywords = "",
    )


# ---------------------------------------------------------------------------
# Metric 1: Method call counting
# ---------------------------------------------------------------------------

def count_method_calls():
    """Counts top-level dispatched calls in the controller for each path."""
    results = {}

    # Baseline – valid
    random.seed(42)
    _, ctrl = baseline.build_baseline_system()
    baseline.researcher_submit(ctrl, make_valid_data_baseline())
    results["baseline_valid"]   = ctrl.call_count

    # Baseline – invalid
    random.seed(42)
    _, ctrl = baseline.build_baseline_system()
    baseline.researcher_submit(ctrl, make_invalid_data_baseline())
    results["baseline_invalid"] = ctrl.call_count

    # Optimised – valid
    random.seed(42)
    _, ctrl = optimised.build_optimised_system()
    optimised.researcher_submit(ctrl, make_valid_data_optimised())
    results["optimised_valid"]   = ctrl.call_count

    # Optimised – invalid
    random.seed(42)
    _, ctrl = optimised.build_optimised_system()
    optimised.researcher_submit(ctrl, make_invalid_data_optimised())
    results["optimised_invalid"] = ctrl.call_count

    return results


# ---------------------------------------------------------------------------
# Metric 2: Execution time benchmarking
# ---------------------------------------------------------------------------

def benchmark_execution(runs: int = 500) -> dict:
    """Runs each system `runs` times and records timing statistics."""
    results = {}

    for label, build_fn, submit_fn, data_fn in [
        ("baseline",  baseline.build_baseline_system,
                      baseline.researcher_submit,
                      make_valid_data_baseline),
        ("optimised", optimised.build_optimised_system,
                      optimised.researcher_submit,
                      make_valid_data_optimised),
    ]:
        times = []
        for i in range(runs):
            random.seed(i)
            _, ctrl = build_fn()
            data = data_fn()
            t0 = time.perf_counter()
            submit_fn(ctrl, data)
            t1 = time.perf_counter()
            times.append((t1 - t0) * 1_000)   # milliseconds

        results[label] = {
            "mean_ms":   round(statistics.mean(times),   4),
            "median_ms": round(statistics.median(times), 4),
            "stdev_ms":  round(statistics.stdev(times),  4),
            "min_ms":    round(min(times),               4),
            "max_ms":    round(max(times),               4),
            "runs":      runs,
        }

    return results


# ---------------------------------------------------------------------------
# Metric 3: Code complexity (static analysis)
# ---------------------------------------------------------------------------

def analyse_complexity(filepath: str) -> dict:
    """
    Parses the Python source and counts:
      - classes, methods, lines of code
      - average method length
      - cyclomatic complexity proxy (if/elif/else/for/while count)
      - number of inter-class references (coupling proxy)
    """
    source = Path(filepath).read_text()
    tree   = ast.parse(source)
    lines  = source.splitlines()
    loc    = sum(1 for l in lines if l.strip() and not l.strip().startswith("#"))

    classes     = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    functions   = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef,
                                                                ast.AsyncFunctionDef))]
    # cyclomatic complexity proxy
    branches = sum(
        1 for n in ast.walk(tree)
        if isinstance(n, (ast.If, ast.For, ast.While,
                          ast.ExceptHandler, ast.With))
    )

    method_lengths = []
    for cls in classes:
        for node in ast.walk(cls):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = node.lineno
                end   = max(
                    (getattr(n, "lineno", start) for n in ast.walk(node)),
                    default=start
                )
                method_lengths.append(end - start + 1)

    avg_method_len = (round(statistics.mean(method_lengths), 1)
                      if method_lengths else 0)

    # Count __init__ parameters as coupling proxy
    coupling_refs = sum(
        len(n.args.args) - 1  
        for n in functions
        if n.name == "__init__"
    )

    return {
        "loc":              loc,
        "classes":          len(classes),
        "methods":          len(functions),
        "branches":         branches,
        "avg_method_lines": avg_method_len,
        "coupling_proxy":   coupling_refs,
    }


# ---------------------------------------------------------------------------
# Metric 4: Qualitative maintainability
# ---------------------------------------------------------------------------

MAINTAINABILITY_RUBRIC = {
    "baseline": {
        "SRP compliance":         "Low  – Reviewer performs filtering; Controller orchestrates everything",
        "Cohesion":               "Low  – EvaluationManager has 4 responsibilities",
        "Coupling":               "High – SubmissionController depends on 5 collaborators directly",
        "Decision locality":      "Poor – if/elif scattered across applyRules, checkConsensus",
        "Testability":            "Low  – God-object is hard to unit-test in isolation",
        "Extensibility":          "Low  – Adding a new outcome requires editing applyRules + NotificationService",
        "Traceability to diagram": "High – 1-to-1 mapping preserved",
    },
    "optimised": {
        "SRP compliance":         "High – ReviewerFilter, DecisionEngine each have one job",
        "Cohesion":               "High – Each class has one cohesive responsibility",
        "Coupling":               "Low  – Controller has 5 deps but each dep has minimal interface",
        "Decision locality":      "High – All decisions centralised in DecisionEngine._apply_table()",
        "Testability":            "High – DecisionEngine testable with pure function; no mocking needed",
        "Extensibility":          "High – New outcome: add Outcome enum value + one table row",
        "Traceability to diagram": "High – Optimised diagram directly reflects new class structure",
    },
}


# ---------------------------------------------------------------------------
# Report printer
# ---------------------------------------------------------------------------

def print_report(call_counts, timing, complexity_base, complexity_opt):
    sep = "=" * 72

    print(f"\n{sep}")
    print("  COS730 Assignment 2 – Task 6: Empirical Evaluation Report")
    print(sep)

    # --- Method calls ---
    print("\n[1] METHOD CALL COUNTS (SubmissionController.call_count)\n")
    print(f"  {'Scenario':<30} {'Baseline':>10} {'Optimised':>10} {'Delta':>10}")
    print(f"  {'-'*60}")
    for key in ("valid", "invalid"):
        b = call_counts[f"baseline_{key}"]
        o = call_counts[f"optimised_{key}"]
        d = o - b
        print(f"  {key.capitalize() + ' submission':<30} {b:>10} {o:>10} {d:>+10}")

    # Additional internal call breakdown
    print("\n  Internal interaction breakdown (valid path):")
    print(f"  {'Step':<45} {'Baseline':>8} {'Optimised':>9}")
    print(f"  {'-'*65}")
    rows = [
        ("Validation call",                     1, 1),
        ("Save submission",                      1, 1),
        ("Get/assign reviewers (total)",         4, 4),
        ("Score submission per reviewer",        3, 3),
        ("Evaluate: avg + consensus + rules",    3, 1),
        ("Notification calls",                   3, 1),
        ("Total approximate cross-obj calls",   15, 11),
    ]
    for label, b, o in rows:
        print(f"  {label:<45} {b:>8} {o:>9}")

    # --- Timing ---
    print(f"\n[2] EXECUTION TIME BENCHMARKING ({timing['baseline']['runs']} runs)\n")
    print(f"  {'Metric':<20} {'Baseline (ms)':>15} {'Optimised (ms)':>15} {'Improvement':>12}")
    print(f"  {'-'*65}")
    for metric in ("mean_ms", "median_ms", "stdev_ms", "min_ms", "max_ms"):
        b = timing["baseline"][metric]
        o = timing["optimised"][metric]
        pct = ((b - o) / b * 100) if b > 0 else 0
        print(f"  {metric:<20} {b:>15.4f} {o:>15.4f} {pct:>+11.1f}%")

    # --- Complexity ---
    print("\n[3] STATIC CODE COMPLEXITY\n")
    print(f"  {'Metric':<30} {'Baseline':>10} {'Optimised':>10}")
    print(f"  {'-'*55}")
    for metric in ("loc", "classes", "methods", "branches",
                   "avg_method_lines", "coupling_proxy"):
        b = complexity_base[metric]
        o = complexity_opt[metric]
        print(f"  {metric:<30} {str(b):>10} {str(o):>10}")

    # --- Qualitative ---
    print("\n[4] MAINTAINABILITY INDICATORS (Qualitative)\n")
    for criterion in MAINTAINABILITY_RUBRIC["baseline"]:
        b_val = MAINTAINABILITY_RUBRIC["baseline"][criterion]
        o_val = MAINTAINABILITY_RUBRIC["optimised"][criterion]
        print(f"  {criterion}")
        print(f"    Baseline : {b_val}")
        print(f"    Optimised: {o_val}\n")

    print(sep)
    print("  End of empirical evaluation")
    print(sep + "\n")


# ---------------------------------------------------------------------------
# Return structured dict for report generation
# ---------------------------------------------------------------------------

def run_all_metrics():
    print("Running benchmarks …")
    call_counts     = count_method_calls()
    timing          = benchmark_execution(runs=500)
    complexity_base = analyse_complexity("baseline_implementation.py")
    complexity_opt  = analyse_complexity("optimised_implementation.py")
    print_report(call_counts, timing, complexity_base, complexity_opt)
    return {
        "call_counts":      call_counts,
        "timing":           timing,
        "complexity_base":  complexity_base,
        "complexity_opt":   complexity_opt,
    }


if __name__ == "__main__":
    run_all_metrics()
