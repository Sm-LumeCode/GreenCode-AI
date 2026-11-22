"""
Command-line interface for GreenCode AI - Member 2 (Analysis Engine).

Usage:
    python -m services.analysis.cli analyze --file <path> [--stdin]
    python -m services.analysis.cli scan --dir <path>

Guarantees:
- Pure structured JSON printed strictly to standard output (stdout)
- Diagnostic logs and error traces printed to standard error (stderr)
- Explicit exit codes:
    0: Analysis completed successfully
    1: File access, encoding, or execution failure
    2: Analyzed code contains syntax errors
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from services.analysis.benchmarking.engine import BenchmarkEngine
from services.analysis.detectors.list_to_set_detector import ListToSetDetector
from services.analysis.energy.registry import (
    get_grid_intensity_preset,
    list_grid_presets,
)
from services.analysis.language_adapters.python_adapter import (
    ParsedModule,
    PythonLanguageAdapter,
    SourceEncodingError,
)
from services.analysis.schemas import (
    AnalysisFinding,
    AnalysisSummary,
    CarbonIntensityConfig,
    CarbonIntensityProvenance,
    FileAnalysisResponse,
    PatchCandidate,
    PowerModelConfig,
)
from services.analysis.verification import verify_candidate_patch

# Ensure standard output and error use UTF-8 on Windows
stdout_reconfigure = getattr(sys.stdout, "reconfigure", None)
stderr_reconfigure = getattr(sys.stderr, "reconfigure", None)
if callable(stdout_reconfigure) and callable(stderr_reconfigure):
    try:
        stdout_reconfigure(encoding="utf-8")
        stderr_reconfigure(encoding="utf-8")
    except Exception:
        pass


def analyze_file(file_path: str, stdin_content: str | None = None) -> FileAnalysisResponse:
    """Core analysis orchestrator for a single source file."""
    adapter = PythonLanguageAdapter()

    if stdin_content is not None:
        parsed: ParsedModule = adapter.parse_string(stdin_content, file_path=file_path)
    else:
        parsed = adapter.parse_file(file_path)

    # 1. Check for encoding errors
    if parsed.encoding_error:
        return FileAnalysisResponse(
            status="error",
            file_path=file_path,
            language="python",
            summary=AnalysisSummary(),
            findings=[],
            error_message=f"Encoding Error: {parsed.encoding_error}",
        )

    # 2. Check for syntax errors
    if parsed.syntax_error:
        err_msg = (
            f"SyntaxError at line {parsed.syntax_error.get('line', 1)}, "
            f"col {parsed.syntax_error.get('column', 1)}: {parsed.syntax_error.get('message', '')}"
        )
        return FileAnalysisResponse(
            status="syntax_error",
            file_path=file_path,
            language="python",
            summary=AnalysisSummary(total_functions_analyzed=0),
            findings=[],
            error_message=err_msg,
        )

    # 3. Run detectors
    detector = ListToSetDetector()
    findings: List[AnalysisFinding] = detector.detect(parsed)

    # 4. Compute summary metrics
    total_fns = len(parsed.functions)
    safe_cnt = sum(1 for f in findings if f.safety.status == "safe")
    uncertain_cnt = sum(1 for f in findings if f.safety.status == "uncertain")
    unsafe_cnt = sum(1 for f in findings if f.safety.status == "unsafe")

    summary = AnalysisSummary(
        total_functions_analyzed=total_fns,
        opportunities_found=len(findings),
        safe_opportunities=safe_cnt,
        uncertain_opportunities=uncertain_cnt,
        unsafe_opportunities=unsafe_cnt,
    )

    return FileAnalysisResponse(
        status="success",
        file_path=file_path,
        language="python",
        summary=summary,
        findings=findings,
    )


def cmd_analyze(args: argparse.Namespace) -> int:
    file_path = os.path.abspath(args.file)

    stdin_content = None
    if args.stdin:
        sys.stderr.write(f"[GreenCode Analysis] Reading source from stdin for {file_path}...\n")
        stdin_content = sys.stdin.read()
    elif not os.path.exists(file_path):
        sys.stderr.write(f"[Error] File not found: {file_path}\n")
        err_response = FileAnalysisResponse(
            status="error",
            file_path=file_path,
            error_message=f"Target file does not exist: {file_path}",
        )
        print(json.dumps(err_response.model_dump(), indent=2))
        return 1

    sys.stderr.write(f"[GreenCode Analysis] Analyzing {file_path}...\n")

    try:
        response = analyze_file(file_path, stdin_content=stdin_content)
    except Exception as e:
        sys.stderr.write(f"[Unexpected Error] {e}\n")
        err_response = FileAnalysisResponse(
            status="error",
            file_path=file_path,
            error_message=str(e),
        )
        print(json.dumps(err_response.model_dump(), indent=2))
        return 1

    # Output pure JSON to stdout
    print(json.dumps(response.model_dump(), indent=2))

    if response.status == "syntax_error":
        return 2
    elif response.status == "error":
        return 1
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    target_dir = os.path.abspath(args.dir)
    if not os.path.exists(target_dir):
        sys.stderr.write(f"[Error] Directory not found: {target_dir}\n")
        return 1

    sys.stderr.write(f"[GreenCode Analysis] Scanning directory {target_dir} for Python files...\n")
    all_responses: List[dict] = []
    total_files = 0
    total_opportunities = 0

    ignore_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache"}

    for root, dirs, files in os.walk(target_dir):
        dirs[:] = [d for d in dirs if d not in ignore_dirs and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                full_path = os.path.join(root, f)
                total_files += 1
                try:
                    res = analyze_file(full_path)
                    if res.findings:
                        all_responses.append(res.model_dump())
                        total_opportunities += len(res.findings)
                except Exception as e:
                    sys.stderr.write(f"[Warning] Failed to analyze {full_path}: {e}\n")

    summary_output = {
        "status": "success",
        "scanned_directory": target_dir,
        "total_files_analyzed": total_files,
        "total_opportunities_found": total_opportunities,
        "files_with_opportunities": len(all_responses),
        "results": all_responses,
    }
    print(json.dumps(summary_output, indent=2))
    return 0


def cmd_benchmark(args: argparse.Namespace) -> int:
    """Executes empirical benchmarking and performance measurement."""
    # 1. Parse the documented model configuration. CPU TDP remains explicit:
    # the workflow cannot infer a machine-specific power rating. RAM is excluded
    # unless its power factor is explicitly configured.
    power_model: Optional[PowerModelConfig] = None
    if args.cpu_power is not None:
        if args.cpu_power <= 0:
            sys.stderr.write("[Error] --cpu-power must be greater than 0.\n")
            return 1
        if args.cpu_idle_power < 0:
            sys.stderr.write("[Error] --cpu-idle-power cannot be negative.\n")
            return 1
        if args.cpu_idle_power > args.cpu_power:
            sys.stderr.write(
                f"[Error] --cpu-idle-power ({args.cpu_idle_power}W) cannot exceed --cpu-power ({args.cpu_power}W).\n"
            )
            return 1
        power_model = PowerModelConfig(
            cpu_tdp_watts=args.cpu_power,
            cpu_idle_watts=args.cpu_idle_power,
            memory_power_watts_per_gb=args.ram_power_per_gb,
        )

    # 2. Parse optional grid carbon intensity with mandatory provenance
    carbon_intensity: Optional[CarbonIntensityConfig] = None
    if args.grid_preset:
        preset = get_grid_intensity_preset(args.grid_preset)
        if not preset:
            sys.stderr.write(
                f"[Error] Unknown grid preset '{args.grid_preset}'. Available presets: {', '.join(list_grid_presets())}\n"
            )
            return 1
        carbon_intensity = preset
    elif args.grid_intensity is not None:
        if not args.grid_source or not args.grid_region or not args.grid_period:
            sys.stderr.write(
                "[Error] Explicit --grid-intensity requires complete provenance metadata: "
                "--grid-source, --grid-region, and --grid-period must all be provided.\n"
            )
            return 1
        if args.grid_intensity <= 0:
            sys.stderr.write("[Error] --grid-intensity must be greater than 0.\n")
            return 1
        carbon_intensity = CarbonIntensityConfig(
            intensity_g_per_kwh=args.grid_intensity,
            provenance=CarbonIntensityProvenance(
                source=args.grid_source,
                region=args.grid_region,
                applicable_period=args.grid_period,
                metric=args.grid_metric,
            ),
        )

    engine = BenchmarkEngine(
        default_iterations=args.iterations,
        default_warmup=args.warmup,
        default_timeout_seconds=args.timeout,
        power_model=power_model,
        carbon_intensity=carbon_intensity,
    )

    # 1. Comparative mode: original vs optimized
    if args.original and args.optimized:
        orig_path = os.path.abspath(args.original)
        opt_path = os.path.abspath(args.optimized)
        if not os.path.isfile(orig_path):
            sys.stderr.write(f"[Error] Original file not found: {orig_path}\n")
            return 1
        if not os.path.isfile(opt_path):
            sys.stderr.write(f"[Error] Optimized file not found: {opt_path}\n")
            return 1

        sys.stderr.write(
            f"[GreenCode Benchmark] Comparing {os.path.basename(orig_path)} vs {os.path.basename(opt_path)} "
            f"({args.iterations} measured iterations, {args.warmup} warmup, {args.timeout}s timeout)...\n"
        )
        comparison = engine.compare(
            original_source=orig_path,
            optimized_source=opt_path,
            iterations=args.iterations,
            warmup_runs=args.warmup,
            timeout_seconds=args.timeout,
            is_file_path=True,
            power_model=power_model,
            carbon_intensity=carbon_intensity,
            orig_measured_joules=args.orig_measured_joules,
            opt_measured_joules=args.opt_measured_joules,
        )
        print(json.dumps(comparison.model_dump(), indent=2))
        if comparison.is_valid_comparison:
            return 0
        if comparison.original.status == "syntax_error" or comparison.optimized.status == "syntax_error":
            return 2
        return 1

    # 2. Single file benchmark mode
    elif args.file:
        file_path = os.path.abspath(args.file)
        if not os.path.isfile(file_path):
            sys.stderr.write(f"[Error] Target benchmark file not found: {file_path}\n")
            return 1

        sys.stderr.write(
            f"[GreenCode Benchmark] Benchmarking {os.path.basename(file_path)} "
            f"({args.iterations} measured iterations, {args.warmup} warmup, {args.timeout}s timeout)...\n"
        )
        result = engine.benchmark_file(
            file_path=file_path,
            iterations=args.iterations,
            warmup_runs=args.warmup,
            timeout_seconds=args.timeout,
            power_model=power_model,
            carbon_intensity=carbon_intensity,
            measured_joules=args.measured_joules,
        )
        print(json.dumps(result.model_dump(), indent=2))
        if result.status == "success":
            return 0
        elif result.status == "syntax_error":
            return 2
        return 1

    # 3. Code string or stdin benchmark mode
    elif args.code or args.stdin:
        code_str = args.code if args.code else sys.stdin.read()
        sys.stderr.write(
            f"[GreenCode Benchmark] Benchmarking code snippet "
            f"({args.iterations} measured iterations, {args.warmup} warmup, {args.timeout}s timeout)...\n"
        )
        result = engine.benchmark_code(
            code_string=code_str,
            iterations=args.iterations,
            warmup_runs=args.warmup,
            timeout_seconds=args.timeout,
            power_model=power_model,
            carbon_intensity=carbon_intensity,
            measured_joules=args.measured_joules,
        )
        print(json.dumps(result.model_dump(), indent=2))
        if result.status == "success":
            return 0
        elif result.status == "syntax_error":
            return 2
        return 1

    else:
        sys.stderr.write(
            "[Error] 'benchmark' command requires either (--original <file> AND --optimized <file>), "
            "--file <path>, --code <snippet>, or --stdin.\n"
        )
        return 1


def cmd_verify(args: argparse.Namespace) -> int:
    """Executes candidate verification, safety, and patch validation."""
    orig_source: str
    file_path: str = "candidate.py"
    if args.file:
        file_path = os.path.abspath(args.file)
        if not os.path.isfile(file_path):
            sys.stderr.write(f"[Error] Original file not found: {file_path}\n")
            return 1
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                orig_source = f.read()
        except Exception as e:
            sys.stderr.write(f"[Error] Failed to read {file_path}: {e}\n")
            return 1
    elif args.original_code:
        orig_source = args.original_code
    else:
        sys.stderr.write("[Error] 'verify' command requires --file <path> or --original-code <str>.\n")
        return 1

    opt_snippet: str
    if args.optimized_code is not None:
        opt_snippet = args.optimized_code
    elif args.optimized_file:
        opt_file_path = os.path.abspath(args.optimized_file)
        if not os.path.isfile(opt_file_path):
            sys.stderr.write(f"[Error] Optimized file not found: {opt_file_path}\n")
            return 1
        try:
            with open(opt_file_path, "r", encoding="utf-8") as f:
                opt_snippet = f.read()
        except Exception as e:
            sys.stderr.write(f"[Error] Failed to read {opt_file_path}: {e}\n")
            return 1
    elif args.stdin:
        opt_snippet = sys.stdin.read()
    else:
        sys.stderr.write("[Error] 'verify' requires --optimized-code, --optimized-file, or --stdin.\n")
        return 1

    if args.start_line is None or args.end_line is None:
        sys.stderr.write("[Error] 'verify' requires --start-line and --end-line.\n")
        return 1

    candidate = PatchCandidate(
        original_source=orig_source,
        optimized_snippet=opt_snippet,
        file_path=file_path,
        start_line=args.start_line,
        end_line=args.end_line,
        candidate_id=args.candidate_id,
        opportunity_id=args.opportunity_id,
    )

    sys.stderr.write(
        f"[GreenCode Verification] Verifying patch for {os.path.basename(file_path)} "
        f"(lines {args.start_line}-{args.end_line})...\n"
    )

    result = verify_candidate_patch(
        candidate=candidate,
        test_command=args.test_command,
        repo_path=args.repo_path,
        timeout_seconds=args.timeout,
    )

    print(json.dumps(result.model_dump(), indent=2))

    if result.verification_passed:
        return 0
    syntax_checks = [c for c in result.checks if "syntax" in c.check_name and not c.passed]
    if syntax_checks:
        return 2
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="greencode-analysis",
        description="GreenCode AI - Member 2: Code Analysis Engine CLI",
    )
    subparsers = parser.add_subparsers(dest="command", help="Analysis subcommand")

    # analyze subcommand
    analyze_parser = subparsers.add_parser("analyze", help="Analyze a single Python file")
    analyze_parser.add_argument("--file", type=str, required=True, help="Path to Python file")
    analyze_parser.add_argument("--stdin", action="store_true", help="Read source code from stdin")

    # scan subcommand
    scan_parser = subparsers.add_parser("scan", help="Scan a directory for Python files")
    scan_parser.add_argument("--dir", type=str, required=True, help="Directory path to scan")

    # benchmark subcommand
    bench_parser = subparsers.add_parser(
        "benchmark",
        help="Benchmark execution time and resource metrics for Python code candidates",
    )
    bench_parser.add_argument("--original", type=str, help="Path to original Python source file")
    bench_parser.add_argument("--optimized", type=str, help="Path to optimized Python source file")
    bench_parser.add_argument("--file", type=str, help="Path to single Python source file to benchmark")
    bench_parser.add_argument("--code", type=str, help="Inline Python source code string to benchmark")
    bench_parser.add_argument("--stdin", action="store_true", help="Read candidate Python source code from stdin")
    bench_parser.add_argument("--iterations", type=int, default=5, help="Number of measured repetitions (default: 5)")
    bench_parser.add_argument("--warmup", type=int, default=1, help="Number of unmeasured warmup repetitions (default: 1)")
    bench_parser.add_argument("--timeout", type=float, default=5.0, help="Process timeout per run in seconds (default: 5.0)")

    # Milestone 3: Power Model Configuration Options
    bench_parser.add_argument("--cpu-power", type=float, default=None, help="CPU Thermal Design Power (TDP) in Watts")
    bench_parser.add_argument("--cpu-idle-power", type=float, default=0.0, help="Baseline idle CPU power in Watts (default: 0.0)")
    bench_parser.add_argument("--ram-power-per-gb", type=float, default=None, help="Memory power factor in Watts per GB of RAM")

    # Milestone 3: Grid Carbon Intensity & Provenance Options
    bench_parser.add_argument("--grid-preset", type=str, default=None, help="Use a verified grid intensity preset with full provenance (e.g. US, US-CA, DE, FR, UK, IN)")
    bench_parser.add_argument("--grid-intensity", type=float, default=None, help="Grid carbon intensity in g/kWh (requires --grid-source, --grid-region, --grid-period)")
    bench_parser.add_argument("--grid-source", type=str, default=None, help="Provenance: Data source authority for grid intensity")
    bench_parser.add_argument("--grid-region", type=str, default=None, help="Provenance: Geographic region for grid intensity")
    bench_parser.add_argument("--grid-period", type=str, default=None, help="Provenance: Applicable year/period for grid intensity")
    bench_parser.add_argument("--grid-metric", type=str, default="CO2e", choices=["CO2e", "CO2"], help="Provenance: Emission metric ('CO2e' or 'CO2', default: 'CO2e')")

    # Milestone 3: Hardware Measured Energy Options
    bench_parser.add_argument("--measured-joules", type=float, default=None, help="Direct hardware energy reading in Joules for single candidate")
    bench_parser.add_argument("--orig-measured-joules", type=float, default=None, help="Direct hardware energy reading in Joules for original candidate")
    bench_parser.add_argument("--opt-measured-joules", type=float, default=None, help="Direct hardware energy reading in Joules for optimized candidate")

    # verify subcommand (Milestone 4)
    verify_parser = subparsers.add_parser(
        "verify",
        help="Validate candidate optimization patch: syntax, structure, safety, and optional isolated tests",
    )
    verify_parser.add_argument("--file", type=str, help="Path to original Python source file")
    verify_parser.add_argument("--original-code", type=str, help="Complete original source code string")
    verify_parser.add_argument("--optimized-code", type=str, help="Optimized code snippet string to splice in")
    verify_parser.add_argument("--optimized-file", type=str, help="Path to file containing optimized code snippet")
    verify_parser.add_argument("--stdin", action="store_true", help="Read optimized code snippet from stdin")
    verify_parser.add_argument("--start-line", type=int, required=True, help="1-based start line of code being replaced")
    verify_parser.add_argument("--end-line", type=int, required=True, help="1-based end line of code being replaced")
    verify_parser.add_argument("--test-command", type=str, default=None, help="Optional test command to run in isolated sandbox")
    verify_parser.add_argument("--repo-path", type=str, default=None, help="Optional path to repository root for test execution context")
    verify_parser.add_argument("--timeout", type=float, default=30.0, help="Test execution timeout in seconds (default: 30.0)")
    verify_parser.add_argument("--candidate-id", type=str, default=None, help="Optional candidate identifier")
    verify_parser.add_argument("--opportunity-id", type=str, default=None, help="Optional opportunity identifier")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "analyze":
        sys.exit(cmd_analyze(args))
    elif args.command == "scan":
        sys.exit(cmd_scan(args))
    elif args.command == "benchmark":
        sys.exit(cmd_benchmark(args))
    elif args.command == "verify":
        sys.exit(cmd_verify(args))
    else:
        parser.print_help(sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

