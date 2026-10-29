#!/usr/bin/env python3
"""
GreenCode AI - VS Code Extension Python Bridge

This bridge provides communication between the VS Code extension and the
GreenCode AI Python backend. It imports and executes existing backend
components (LanguageAdapter, MLOptimizationDetector, AIProvider, Sandbox, Benchmarker)
without modifying any core backend modules.
"""

import sys
import os
import json
import argparse
from typing import Dict, Any, List

# Ensure UTF-8 output encoding across platforms
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def resolve_greencode_path(custom_backend_path: str = "", target_file: str = ""):
    """Dynamically locates and injects the GreenCode repository root into sys.path."""
    def check_candidate(d: str):
        if not d or not os.path.exists(d):
            return None
        # Check if greencode/core/interfaces.py exists directly inside d
        if os.path.exists(os.path.join(d, "greencode", "core", "interfaces.py")):
            return d
        # Check if GreenCode-AI child folder exists
        sub = os.path.join(d, "GreenCode-AI")
        if os.path.exists(os.path.join(sub, "greencode", "core", "interfaces.py")):
            return sub
        return None

    ext_python_dir = os.path.dirname(os.path.abspath(__file__))
    ext_dir = os.path.dirname(ext_python_dir)
    ext_parent = os.path.dirname(ext_dir)

    starting_points = [
        custom_backend_path,
        os.environ.get("GREENCODE_PATH", ""),
        r"c:\Users\LENOVO -4HIN\OneDrive\Desktop\aiml\GreenCode-AI",
        target_file,
        os.getcwd(),
        ext_parent,
        ext_dir,
        ext_python_dir,
    ]


    for start in starting_points:
        if not start:
            continue
        cur = os.path.abspath(start)
        if os.path.isfile(cur):
            cur = os.path.dirname(cur)
        # Traverse upwards up to 6 directory levels
        for _ in range(6):
            found = check_candidate(cur)
            if found:
                if found not in sys.path:
                    sys.path.insert(0, found)
                return found
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent

    return None



def cmd_check_env(args):
    """Verifies Python runtime environment, dependencies, and backend availability."""
    repo_path = resolve_greencode_path(args.backend_path)
    report = {
        "python_version": sys.version,
        "executable": sys.executable,
        "repo_path_found": repo_path is not None,
        "repo_path": repo_path or "",
        "dependencies": {},
        "ready": False
    }

    # Check dependencies
    for dep in ("sklearn", "psutil", "numpy"):
        try:
            mod = __import__(dep)
            report["dependencies"][dep] = {
                "available": True,
                "version": getattr(mod, "__version__", "unknown")
            }
        except ImportError as e:
            report["dependencies"][dep] = {
                "available": False,
                "error": str(e)
            }

    # Check greencode imports
    try:
        from greencode.adapters.python_adapter import PythonLanguageAdapter
        from greencode.ml.detector import MLOptimizationDetector
        from greencode.ai.provider import BaseAIProvider
        report["greencode_modules"] = {
            "adapter": True,
            "detector": True,
            "ai_provider": True
        }
        deps_ok = all(d["available"] for d in report["dependencies"].values())
        report["ready"] = deps_ok and (repo_path is not None)
    except Exception as e:
        report["greencode_modules"] = {
            "error": str(e)
        }
        report["ready"] = False

    print(json.dumps({"status": "success" if report["ready"] else "warning", "data": report}))


def cmd_analyze(args):
    """Analyzes a Python file for computational bottlenecks and candidate optimizations."""
    repo_path = resolve_greencode_path(args.backend_path, args.file)
    if not repo_path:
        print(json.dumps({
            "status": "error",
            "error_code": "BACKEND_NOT_FOUND",
            "message": "GreenCode AI backend package could not be located in workspace."
        }))
        return

    filepath = os.path.abspath(args.file)
    if not os.path.exists(filepath):
        # Fallback: Virtual diff or in-memory URI path. Locate real file by basename in repo
        filename = os.path.basename(filepath)
        for root, dirs, files in os.walk(repo_path):
            if filename in files:
                filepath = os.path.join(root, filename)
                break

    if not os.path.exists(filepath) and not args.stdin:
        print(json.dumps({
            "status": "error",
            "error_code": "FILE_NOT_FOUND",
            "message": f"Target file does not exist: {filepath}"
        }))
        return


    if args.stdin:
        code = sys.stdin.read()
    else:
        with open(filepath, "r", encoding="utf-8") as f:
            code = f.read()

    try:
        from greencode.adapters.python_adapter import PythonLanguageAdapter
        from greencode.ml.detector import MLOptimizationDetector
        from greencode.ai.provider import BaseAIProvider
    except ImportError as e:
        print(json.dumps({
            "status": "error",
            "error_code": "IMPORT_ERROR",
            "message": f"Failed to import GreenCode modules: {str(e)}"
        }))
        return

    adapter = PythonLanguageAdapter()
    if not adapter.validate_syntax(code):
        print(json.dumps({
            "status": "error",
            "error_code": "SYNTAX_ERROR",
            "message": "File contains Python syntax errors. Fix syntax before running GreenCode analysis."
        }))
        return

    features_list = adapter.extract_features(filepath, code)
    detector = MLOptimizationDetector()
    ai_provider = BaseAIProvider()

    opportunities: List[Dict[str, Any]] = []

    for idx, feat in enumerate(features_list):
        detection = detector.predict_opportunity(feat)
        if detection.has_opportunity:
            candidate = ai_provider.generate_optimization(
                filepath=filepath,
                original_code=code,
                features=feat,
                detection=detection
            )

            opp_dict = {
                "id": f"opp-{idx}-{feat.function_name}",
                "function_name": feat.function_name,
                "line_start": feat.line_start,
                "line_end": feat.line_end,
                "category": detection.category.value,
                "priority": detection.priority.value,
                "confidence": round(float(detection.confidence), 4),
                "reason": detection.reason,
                "features": feat.to_dict(),
                "patch": {
                    "line_start": candidate.line_start,
                    "line_end": candidate.line_end,
                    "original_code": candidate.original_code,
                    "optimized_code": candidate.optimized_code,
                    "explanation": candidate.explanation,
                    "category": candidate.optimization_category.value,
                    "confidence": round(float(candidate.confidence), 4)
                }
            }
            opportunities.append(opp_dict)

    result = {
        "status": "success",
        "file": filepath,
        "language": "Python",
        "summary": {
            "total_functions_analyzed": len(features_list),
            "opportunities_found": len(opportunities)
        },
        "opportunities": opportunities,
        "all_features": [f.to_dict() for f in features_list]
    }

    print(json.dumps(result))


def cmd_record_feedback(args):
    """Records developer Accept/Reject decision into SQLite experiment store."""
    repo_path = resolve_greencode_path(args.backend_path, args.file)
    if not repo_path:
        print(json.dumps({"status": "error", "message": "Backend not found."}))
        return

    filepath = os.path.abspath(args.file)
    if not os.path.exists(filepath):
        filename = os.path.basename(filepath)
        for root, dirs, files in os.walk(repo_path):
            if filename in files:
                filepath = os.path.join(root, filename)
                break

    try:
        from greencode.storage.database import ExperimentStore
        from greencode.core.types import (
            VerifiedCandidate, CandidatePatch, TestResult,
            BenchmarkMetrics, EnergyEstimate, CarbonEstimate, OptimizationCategory
        )

        store = ExperimentStore(os.path.join(repo_path, "greencode_experiments.db"))

        cand = CandidatePatch(
            filepath=filepath,
            line_start=args.line_start or 1,
            line_end=args.line_end or 1,

            original_code="",
            optimized_code="",
            explanation=args.explanation or "",
            optimization_category=OptimizationCategory(args.category),
            confidence=float(args.confidence or 0.0)
        )
        test_res = TestResult(passed=True, total_tests=1, passed_tests=1, failed_tests=0, output="Applied in editor")
        metrics = BenchmarkMetrics(median_time_ms=0.0, cpu_percent=0.0, peak_memory_mb=0.0, runs=1)
        energy = EnergyEstimate(energy_joules=0.0, energy_kwh=0.0)
        carbon = CarbonEstimate(carbon_g_co2=0.0, grid_intensity_g_kwh=475.0)

        verified = VerifiedCandidate(
            candidate=cand,
            test_result=test_res,
            original_metrics=metrics,
            optimized_metrics=metrics,
            original_energy=energy,
            optimized_energy=energy,
            original_carbon=carbon,
            optimized_carbon=carbon,
            runtime_diff_pct=0.0,
            energy_diff_pct=0.0,
            carbon_diff_pct=0.0,
        )

        store.record_experiment(verified, accepted=(args.decision.lower() in ("accept", "1", "true")))
        stats = store.get_summary_stats()
        print(json.dumps({"status": "success", "stats": stats}))

    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))


def cmd_scan_workspace(args):
    """Scans all Python files in a directory or workspace, detecting energy bottlenecks."""
    repo_path = resolve_greencode_path(args.backend_path, args.dir)
    if not repo_path:
        print(json.dumps({
            "status": "error",
            "error_code": "BACKEND_NOT_FOUND",
            "message": "GreenCode AI backend package could not be located in workspace or environment."
        }))
        return

    target_dir = os.path.abspath(args.dir)
    if not os.path.exists(target_dir):
        print(json.dumps({
            "status": "error",
            "error_code": "DIR_NOT_FOUND",
            "message": f"Target directory does not exist: {target_dir}"
        }))
        return

    try:
        from greencode.adapters.python_adapter import PythonLanguageAdapter
        from greencode.ml.detector import MLOptimizationDetector
        from greencode.ai.provider import BaseAIProvider
    except ImportError as e:
        print(json.dumps({
            "status": "error",
            "error_code": "IMPORT_ERROR",
            "message": f"Failed to import GreenCode modules: {str(e)}"
        }))
        return

    adapter = PythonLanguageAdapter()
    detector = MLOptimizationDetector()
    ai_provider = BaseAIProvider()

    # Fast exclusion set for large projects (dependencies, build artifacts, environments)
    ignore_dirs = {
        ".git", ".svn", ".hg", "node_modules", "__pycache__",
        "venv", ".venv", "env", ".env", "dist", "build", ".eggs",
        ".tox", ".pytest_cache", ".mypy_cache", ".idea", ".vscode",
        "site-packages", "target", "bin", "obj"
    }

    def should_skip_dir(name: str) -> bool:
        lower = name.lower()
        if lower in ignore_dirs:
            return True
        if lower.startswith("."):
            return True
        if lower.startswith("venv") or lower.startswith("env"):
            return True
        if "site-packages" in lower:
            return True
        return False

    files_report = {}
    total_files = 0
    files_with_bottlenecks = 0
    total_opportunities = 0

    for root, dirs, files in os.walk(target_dir):
        # In-place directory filtering prevents descending into massive folders
        dirs[:] = [d for d in dirs if not should_skip_dir(d)]
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            # Skip hidden files and test files to focus on core code
            if f.startswith(".") or f.startswith("test_") or f.endswith("_test.py"):
                continue

            filepath = os.path.join(root, f)
            # Skip massive files (> 2MB) such as auto-generated protobufs or data dumps
            try:
                if os.path.getsize(filepath) > 2 * 1024 * 1024:
                    continue
            except OSError:
                continue

            total_files += 1

            try:
                with open(filepath, "r", encoding="utf-8") as fp:
                    code = fp.read()

                if not adapter.validate_syntax(code):
                    continue

                features_list = adapter.extract_features(filepath, code)
                file_opps = []

                for idx, feat in enumerate(features_list):
                    detection = detector.predict_opportunity(feat)
                    if detection.has_opportunity:
                        candidate = ai_provider.generate_optimization(
                            filepath=filepath,
                            original_code=code,
                            features=feat,
                            detection=detection
                        )
                        file_opps.append({
                            "id": f"opp-{idx}-{feat.function_name}",
                            "function_name": feat.function_name,
                            "line_start": feat.line_start,
                            "line_end": feat.line_end,
                            "category": detection.category.value,
                            "priority": detection.priority.value,
                            "confidence": round(float(detection.confidence), 4),
                            "reason": detection.reason,
                            "features": feat.to_dict(),
                            "patch": {
                                "line_start": candidate.line_start,
                                "line_end": candidate.line_end,
                                "original_code": candidate.original_code,
                                "optimized_code": candidate.optimized_code,
                                "explanation": candidate.explanation,
                                "category": candidate.optimization_category.value,
                                "confidence": round(float(candidate.confidence), 4)
                            }
                        })

                if file_opps:
                    files_with_bottlenecks += 1
                    total_opportunities += len(file_opps)

                files_report[filepath] = {
                    "opportunities_count": len(file_opps),
                    "opportunities": file_opps,
                    "functions_analyzed": len(features_list)
                }

            except Exception:
                continue

    result = {
        "status": "success",
        "root_dir": target_dir,
        "summary": {
            "total_files_analyzed": total_files,
            "files_with_bottlenecks": files_with_bottlenecks,
            "total_opportunities": total_opportunities
        },
        "files": files_report
    }

    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description="GreenCode AI VS Code Bridge")
    parser.add_argument("--backend-path", type=str, default="", help="Path to GreenCode Python root directory")

    subparsers = parser.add_subparsers(dest="command", help="Subcommand to execute")

    # Command: check-env
    subparsers.add_parser("check-env", help="Check python environment and dependencies")

    # Command: analyze
    analyze_parser = subparsers.add_parser("analyze", help="Analyze code file")
    analyze_parser.add_argument("--file", type=str, required=True, help="Target file path")
    analyze_parser.add_argument("--stdin", action="store_true", help="Read code content from standard input")

    # Command: scan-workspace
    scan_parser = subparsers.add_parser("scan-workspace", help="Scan entire directory/workspace")
    scan_parser.add_argument("--dir", type=str, required=True, help="Root directory to scan")

    # Command: record-feedback
    fb_parser = subparsers.add_parser("record-feedback", help="Record accept/reject feedback")
    fb_parser.add_argument("--file", type=str, required=True)
    fb_parser.add_argument("--decision", type=str, required=True, choices=["accept", "reject"])
    fb_parser.add_argument("--category", type=str, default="GENERAL")
    fb_parser.add_argument("--confidence", type=float, default=0.0)
    fb_parser.add_argument("--explanation", type=str, default="")
    fb_parser.add_argument("--line-start", type=int, default=1)
    fb_parser.add_argument("--line-end", type=int, default=1)

    args = parser.parse_args()

    if args.command == "check-env":
        cmd_check_env(args)
    elif args.command == "analyze":
        cmd_analyze(args)
    elif args.command == "scan-workspace":
        cmd_scan_workspace(args)
    elif args.command == "record-feedback":
        cmd_record_feedback(args)
    else:
        parser.print_help(sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

