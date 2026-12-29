#!/usr/bin/env python3
"""
GreenCode AI - VS Code Extension Python Bridge

Integrates the VS Code Extension with:
1. Member 2 (services/analysis): AST parsing, ListToSetDetector, patch reconstruction,
   candidate verification, and empirical benchmarking/SCI energy estimation.
2. Member 1 (services/ai-ml): Opportunity scoring, candidate generation (DemoProvider / LLM),
   and consent-gated telemetry feedback logging.
"""
from __future__ import annotations

import sys
import os
import json
import argparse
import asyncio
import re
import ast
import logging
import tempfile
import subprocess
from typing import Any, Coroutine, Dict, List, Literal, Optional, TypeVar, cast

_T = TypeVar("_T")


def _run_async(coro: Coroutine[Any, Any, _T]) -> _T:
    """Run an async coroutine synchronously."""
    try:
        return asyncio.run(coro)
    except RuntimeError:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()

# Ensure UTF-8 output encoding across platforms
for stream in (sys.stdout, sys.stderr):
    reconfig = getattr(stream, "reconfigure", None)
    if callable(reconfig):
        try:
            reconfig(encoding="utf-8")
        except Exception:
            pass


def resolve_greencode_path(custom_backend_path: str = "", target_file: str = "") -> Optional[str]:
    """Dynamically locates and injects the GreenCode repository root and service packages into sys.path."""
    def check_candidate(d: str) -> Optional[str]:
        if not d or not os.path.exists(d):
            return None
        # Direct services folder inside d
        if os.path.exists(os.path.join(d, "services", "analysis", "cli.py")) or os.path.exists(os.path.join(d, "services", "analysis", "__init__.py")):
            return d
        # GreenCode-AI child folder
        sub = os.path.join(d, "GreenCode-AI")
        if os.path.exists(os.path.join(sub, "services", "analysis", "cli.py")) or os.path.exists(os.path.join(sub, "services", "analysis", "__init__.py")):
            return sub
        # Legacy fallback
        if os.path.exists(os.path.join(d, "greencode", "core", "interfaces.py")):
            return d
        return None

    ext_python_dir = os.path.dirname(os.path.abspath(__file__))
    ext_dir = os.path.dirname(ext_python_dir)
    ext_parent = os.path.dirname(ext_dir)

    starting_points = [
        custom_backend_path,
        target_file,
        os.environ.get("GREENCODE_PATH", ""),
        os.getcwd(),
        ext_python_dir,
        ext_dir,
        ext_parent,
    ]

    for start in starting_points:
        if not start:
            continue
        cur = os.path.abspath(start)
        if os.path.isfile(cur):
            cur = os.path.dirname(cur)
        for _ in range(6):
            found = check_candidate(cur)
            if found:
                for p in (
                    found,
                    os.path.join(found, "services", "analysis"),
                    os.path.join(found, "services", "ai-ml"),
                ):
                    if os.path.exists(p) and p not in sys.path:
                        sys.path.insert(0, p)
                return found
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent

    return None


# Eagerly initialize sys.path with service directories upon module import
_REPO_ROOT = resolve_greencode_path()


def _safe_error_message(error: Exception) -> str:
    """Redact credentials before errors cross the bridge JSON boundary."""
    message = str(error)
    message = re.sub(r"gsk_[A-Za-z0-9_-]{20,}", "gsk_***[REDACTED]***", message)
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        try:
            from app.config import Settings
            key = Settings().get_groq_api_key().strip()
        except Exception:
            key = ""
    return message.replace(key, "***[REDACTED]***") if key else message


def cmd_check_env(args):
    """Verifies Python runtime environment, dependencies, and backend services availability."""
    repo_path = resolve_greencode_path(args.backend_path)
    report: Dict[str, Any] = {
        "python_version": sys.version,
        "executable": sys.executable,
        "repo_path_found": repo_path is not None,
        "repo_path": repo_path or "",
        "dependencies": {},
        "ready": False,
        "services": {},
    }

    try:
        from app.config import Settings
        effective = Settings()
        selected_provider = "demo" if effective.greencode_mode == "mock" else effective.llm_provider
        report["generation"] = {
            "mode": effective.greencode_mode,
            "requested_provider": effective.llm_provider,
            "selected_provider": selected_provider,
            "model": effective.groq_model if selected_provider == "groq" else effective.ollama_model if selected_provider == "ollama" else None,
            "api_key_configured": bool(effective.get_groq_api_key().strip()) if selected_provider == "groq" else None,
            "env_file": str(effective.model_config.get("env_file")),
        }
    except Exception as exc:
        report["generation"] = {"status": "error", "message": _safe_error_message(exc)}

    # Check external dependencies
    for dep in ("sklearn", "psutil", "numpy", "radon", "pydantic", "pydantic_settings"):
        try:
            mod = __import__(dep)
            report["dependencies"][dep] = {
                "available": True,
                "version": getattr(mod, "__version__", "unknown"),
            }
        except ImportError as e:
            report["dependencies"][dep] = {
                "available": False,
                "error": str(e),
            }

    # Check Member 2 (services/analysis) and Member 1 (services/ai-ml) components
    try:
        from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter
        from services.analysis.detectors.list_to_set_detector import ListToSetDetector
        from services.analysis.verification import verify_candidate_patch
        from services.analysis.benchmarking.engine import BenchmarkEngine
        report["services"]["analysis_engine"] = True
    except Exception as e:
        report["services"]["analysis_engine"] = False
        report["services"]["analysis_error"] = str(e)

    try:
        from generation.providers.demo import DemoProvider
        from detector.rules import evaluate_rules
        from opportunity.scorer_v1 import score_opportunity
        report["services"]["ai_ml_service"] = True
    except Exception as e:
        report["services"]["ai_ml_service"] = False
        report["services"]["ai_ml_error"] = str(e)

    core_deps_ok = all(
        report["dependencies"].get(d, {}).get("available", False)
        for d in ("sklearn", "psutil", "numpy", "pydantic")
    )
    services_ok = report["services"].get("analysis_engine", False) and report["services"].get("ai_ml_service", False)
    report["ready"] = core_deps_ok and services_ok and (repo_path is not None)

    # Legacy greencode_modules key for backward compatibility with extension UI
    report["greencode_modules"] = {
        "adapter": report["services"].get("analysis_engine", False),
        "detector": report["services"].get("analysis_engine", False),
        "ai_provider": report["services"].get("ai_ml_service", False),
    }

    # ── AIML status: ML detector model ────────────────────────────────────────
    try:
        from detector.model import MLDetectorModel, RUNTIME_FEATURE_SCHEMA
        from detector.model import MLDetectorModel, EXTENDED_FEATURE_SCHEMA, BASELINE_RUNTIME_FEATURE_SCHEMA
        from app.config import Settings as _AiSettings
        _ai_settings = _AiSettings()
        _ml_model_check = MLDetectorModel(_ai_settings.ml_model_path)
        _ml_loaded = _ml_model_check.load()
        _reg_loaded = getattr(_ml_model_check, "is_regressor_loaded", False)
        report["aiml"] = {
            "model_loaded": _ml_loaded,
            "regressor_loaded": _reg_loaded,
            "model_path": str(_ai_settings.ml_model_path),
            "feature_schema": list(RUNTIME_FEATURE_SCHEMA),
            "status": "AIML ACTIVE — ML model loaded and ready for inference" if _ml_loaded
                      else "AIML NOT ACTIVE — model artifact not found or failed adoption gate. Run: cd services/ai-ml && python -m detector.train_runtime",
            "feature_schema": list(_ml_model_check.feature_schema),
            "feature_schema_version": _ml_model_check.feature_schema_version,
            "status": "AIML ACTIVE — Opportunity Classifier + Benefit Regressor loaded" if (_ml_loaded and _reg_loaded)
                      else "AIML ACTIVE — Opportunity Classifier loaded" if _ml_loaded
                      else "AIML NOT ACTIVE — model artifact not found or failed adoption gate. Run: cd services/ai-ml && python -m detector.train_measurement_models",
        }
    except Exception as _aiml_exc:
        report["aiml"] = {"model_loaded": False, "status": f"AIML check error: {_aiml_exc}"}
        report["aiml"] = {"model_loaded": False, "regressor_loaded": False, "status": f"AIML check error: {_aiml_exc}"}

    print(json.dumps({"status": "success" if report["ready"] else "warning", "data": report}))


# ─────────────────────────────────────────────────────────────────────────────
# Module-level DetectorPipeline singleton (lazy, safe — None if unavailable)
# ─────────────────────────────────────────────────────────────────────────────
_DETECTOR_PIPELINE_INSTANCE: Any = None  # True instance | False (unavailable)
_DETECTOR_PIPELINE_INITIALIZED: bool = False


def _get_detector_pipeline() -> Any:
    """
    Return a DetectorPipeline singleton, or None if the ML model is not loaded.
    Thread-unsafe but acceptable (single-threaded bridge process).
    """
    global _DETECTOR_PIPELINE_INSTANCE, _DETECTOR_PIPELINE_INITIALIZED
    if not _DETECTOR_PIPELINE_INITIALIZED:
        _DETECTOR_PIPELINE_INITIALIZED = True
        try:
            from detector.pipeline import DetectorPipeline
            from app.config import Settings as _PipelineSettings
            _pipeline = DetectorPipeline(_PipelineSettings())
            _DETECTOR_PIPELINE_INSTANCE = _pipeline
        except Exception as _pipe_exc:
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "DetectorPipeline unavailable (rule baseline active): %s", _pipe_exc
            )
            _DETECTOR_PIPELINE_INSTANCE = None
    return _DETECTOR_PIPELINE_INSTANCE


def _to_aiml_vector(v2: Any) -> Any:
    """Bridge converter from Member 2 CodeFeatureVector to Member 1 CodeFeatureVector."""
    if v2 is None:
        return None
    from api.models import CodeFeatureVector as AIMLCodeFeatureVector, SourceRange as AIMLSourceRange
    start_l = 1
    end_l = 1
    sr = getattr(v2, "source_range", None)
    if sr is not None:
        start_l = getattr(sr, "start_line", 1)
        end_l = getattr(sr, "end_line", 1)
    return AIMLCodeFeatureVector(
        file_path=getattr(v2, "file_path", ""),
        symbol=getattr(v2, "symbol", ""),
        language=getattr(v2, "language", "python"),
        cyclomatic_complexity=getattr(v2, "cyclomatic_complexity", 1),
        loop_depth=getattr(v2, "loop_depth", 0),
        has_nested_loops=getattr(v2, "has_nested_loops", False),
        repeated_calls_in_loop=getattr(v2, "repeated_calls_in_loop", False),
        large_alloc_in_loop=getattr(v2, "large_alloc_in_loop", False),
        has_unsafe_eval=getattr(v2, "has_unsafe_eval", False),
        has_side_effects=getattr(v2, "has_side_effects", False),
        loc=getattr(v2, "loc", 1),
        source_range=AIMLSourceRange(start_line=start_l, end_line=end_l),
    )


def _analyze_code_content(repo_path: str, filepath: str, code: str) -> Dict[str, Any]:
    """Analyzes Python code using Member 2's AST adapter and Member 1's opportunity evaluation.
    ML augmentation via DetectorPipeline is applied when a trained model is available."""
    from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter
    from services.analysis.detectors.list_to_set_detector import ListToSetDetector
    from services.analysis.verification.patch_builder import reconstruct_patch
    from services.analysis.verification import verify_candidate_patch
    from services.analysis.schemas import PatchCandidate, PowerModelConfig
    from app.schemas.models import CandidateResponse, GenerateRequest

    def trace(message: str) -> None:
        print(f"[GreenCode trace] {message}", file=sys.stderr, flush=True)

    # ── AIML: Lazy-load DetectorPipeline singleton ─────────────────────────
    _pipeline = _get_detector_pipeline()
    _ml_active = (_pipeline is not None) and _pipeline._ml_model.is_loaded
    trace(f"aiml_status model_loaded={_ml_active} pipeline_available={_pipeline is not None}")

    trace(f"analysis_start file={filepath} backend_root={repo_path} source_chars={len(code)}")
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code, file_path=filepath)

    if parsed.encoding_error:
        return {
            "status": "error",
            "file": filepath,
            "error_code": "ENCODING_ERROR",
            "message": f"Source Encoding Error: {parsed.encoding_error}",
        }

    if parsed.syntax_error:
        err_msg = (
            f"SyntaxError at line {parsed.syntax_error.get('line', 1)}, "
            f"col {parsed.syntax_error.get('column', 1)}: {parsed.syntax_error.get('message', '')}"
        )
        return {
            "status": "syntax_error",
            "file": filepath,
            "error_code": "SYNTAX_ERROR",
            "message": err_msg,
        }

    # 1. Run Member 2 ListToSetDetector (PY-MEM-001)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)
    trace(f"detection findings={len(findings)}")

    def finding_diagnostics(items: List[Any]) -> List[Dict[str, Any]]:
        from opportunity.scorer_v1 import score_opportunity
        from app.config import Settings
        effective_settings = Settings()
        selected_provider = "demo" if effective_settings.greencode_mode == "mock" else effective_settings.llm_provider
        result = []
        for finding in items:
            fn_meta = next((fn for fn in parsed.functions if fn.name == finding.symbol), None)
            feature_vector = fn_meta.to_member1_feature_vector(file_path=filepath) if fn_meta else None
            score = score_opportunity(finding, feature_vector)

            # ── AIML: ML confidence augmentation via DetectorPipeline ──────────
            ml_confidence: Optional[float] = None
            ml_confidence_kind: str = "rule_based"
            if _pipeline is not None and feature_vector is not None:
                try:
                    aiml_vec = _to_aiml_vector(feature_vector)
                    detect_resp = _pipeline.run(aiml_vec)
                    ml_confidence = detect_resp.confidence.value
                    ml_confidence_kind = detect_resp.confidence_kind
                    trace(
                        f"aiml_inference finding={finding.finding_id} "
                        f"confidence_kind={ml_confidence_kind} "
                        f"confidence={ml_confidence:.4f} "
                        f"safety_vetoed={detect_resp.safety_vetoed}"
                    )
                except Exception as _ml_exc:
                    trace(f"aiml_inference_error finding={finding.finding_id} error={_ml_exc}")

            result.append({
                "id": finding.finding_id,
                "pattern": finding.rule_id,
                "detector": "services.analysis.detectors.list_to_set_detector.ListToSetDetector",
                "provider_selected": selected_provider,
                "provider_called": False,
                "symbol": finding.symbol,
                "start_line": finding.range.start_line,
                "end_line": finding.range.end_line,
                "score": score.opportunity_score,
                "score_bucket": score.bucket,
                "scorer_suppression_reasons": [e.removeprefix("Suppressed: ") for e in score.evidence if e.startswith("Suppressed:")],
                "safety_status": finding.safety.status,
                "safety_reasons": finding.safety.reasons,
                # AIML augmentation fields (None when model not loaded)
                "ml_confidence": ml_confidence,
                "ml_confidence_kind": ml_confidence_kind,
            })
        return result

    # The detector's original rule covers ``item in list`` only. Recognize the
    # narrowly supported nested-record equality shape via the same deterministic
    # rewriter used as generation preflight; no finding is emitted unless that
    # rewriter proves its structural preconditions.
    if not findings:
        from generation.providers.demo import DemoProvider
        probe = DemoProvider().generate_sync(GenerateRequest(
            opportunity_id="record-index-preflight", original_code=code,
            pattern="PY-INDEX-001", provider="demo",
        ))
        trace(f"record_preflight candidate_present={bool(probe.optimized_code.strip())} candidate_changed={bool(probe.optimized_code.strip()) and probe.optimized_code.strip() != code.strip()} pattern=PY-INDEX-001")
        if probe.optimized_code.strip():
            from services.analysis.schemas import AnalysisFinding, SafetyReport, SourceRange, VSCodePosition
            tree = ast.parse(code)
            fn = next((node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
            if fn is not None:
                lines = code.splitlines()
                findings = [AnalysisFinding(
                    finding_id=f"opp-{fn.name}-record-index", file_path=filepath,
                    symbol=fn.name, language="python", rule_id="PY-INDEX-001",
                    category="INEFFICIENT_LOOP",
                    range=SourceRange(start_line=fn.lineno, start_col=1,
                        end_line=fn.end_lineno or fn.lineno, end_col=len(lines[(fn.end_lineno or fn.lineno)-1]) + 1,
                        vscode_start=VSCodePosition(line=fn.lineno-1, character=0),
                        vscode_end=VSCodePosition(line=(fn.end_lineno or fn.lineno)-1,
                            character=len(lines[(fn.end_lineno or fn.lineno)-1]))),
                    snippet="\n".join(lines[fn.lineno-1:fn.end_lineno]),
                    description="Repeated nested record scan can use a precomputed dictionary index.",
                    safety=SafetyReport(is_safe=True, status="safe", reasons=[], assumptions=[]),
                )]

    # Independent narrow rules for the supported demo patterns. Each preflight
    # uses the same deterministic rewriter used by the Demo provider; no finding
    # is emitted unless that rule can identify and transform a complete function.
    from generation.providers.demo import DemoProvider, detect_supported_rule_shape
    from services.analysis.schemas import AnalysisFinding, SafetyReport, SourceRange, VSCodePosition
    supported_rules = {
        "PY-EVENT-SET-001": "Build a set of active user IDs once, then filter events while preserving event order and duplicates.",
        "PY-INVARIANT-HOIST-001": "Hoist a pure, invariant surcharge sum out of the per-order loop without changing the rounding expression.",
        "PY-CATEGORY-COUNT-001": "Count statically safe string categories in one product pass while preserving category key order.",
        "PY-DUPLICATE-SET-001": "Find duplicate IDs in linear time using a seen set instead of repeated prefix scans.",
    }
    tree_for_rules = ast.parse(code)
    original_functions = {
        node.name: node for node in ast.walk(tree_for_rules)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    present_rule_ids = {finding.rule_id for finding in findings}
    for pattern, description in supported_rules.items():
        if pattern in present_rule_ids:
            continue
        try:
            probe = DemoProvider().generate_sync(GenerateRequest(
                opportunity_id=f"{pattern}-preflight", original_code=code,
                pattern=pattern, provider="demo",
            ))
        except Exception as exc:
            trace(f"rule_preflight pattern={pattern} failed={_safe_error_message(exc)}")
            continue
        shape = detect_supported_rule_shape(code, pattern)
        changed_name = None
        if probe.optimized_code.strip():
            try:
                candidate_tree = ast.parse(probe.optimized_code)
                candidate_functions = {
                    node.name: node for node in ast.walk(candidate_tree)
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                }
                changed_name = next((name for name, node in original_functions.items()
                                     if name in candidate_functions
                                     and ast.dump(node, include_attributes=False)
                                     != ast.dump(candidate_functions[name], include_attributes=False)), None)
            except SyntaxError:
                pass
        fn = original_functions.get(changed_name or (shape[0] if shape else ""))
        if fn is None or fn.end_lineno is None:
            continue
        lines = code.splitlines()
        end_line = fn.end_lineno
        finding_id = f"opp-{fn.name}-{pattern}"
        safe_candidate = bool(probe.optimized_code.strip() and changed_name)
        unsupported_reason = probe.explanation or f"No safe {pattern} transformation is available for this source shape."
        if safe_candidate:
            findings = [f for f in findings if not (f.symbol == fn.name and f.rule_id == "R-LOOP-LIST-MEMBERSHIP")]
        findings.append(AnalysisFinding(
            finding_id=finding_id, file_path=filepath, symbol=fn.name,
            language="python", rule_id=pattern, category="INEFFICIENT_LOOP",
            range=SourceRange(start_line=fn.lineno, start_col=1, end_line=end_line,
                end_col=len(lines[end_line - 1]) + 1,
                vscode_start=VSCodePosition(line=fn.lineno - 1, character=0),
                vscode_end=VSCodePosition(line=end_line - 1, character=len(lines[end_line - 1]))),
            snippet="\n".join(lines[fn.lineno - 1:end_line]), description=description,
            safety=SafetyReport(is_safe=safe_candidate,
                status="safe" if safe_candidate else "uncertain",
                reasons=[] if safe_candidate else [unsupported_reason],
                assumptions=["The rule-specific static preconditions were proven for the supported source shape."] if safe_candidate else []),
        ))
        present_rule_ids.add(pattern)
        trace(f"rule_detected id={finding_id} pattern={pattern} symbol={fn.name}")

    opportunities: List[Dict[str, Any]] = []
    withheld_findings: List[Dict[str, str]] = []
    from app.config import Settings
    from generation.providers.demo import DemoProvider as _DemoProvider
    settings = Settings()
    mode = settings.greencode_mode
    provider_name = "demo" if mode == "mock" else settings.llm_provider
    trace(f"generation_config env_file={settings.model_config.get('env_file')} mode={mode} selected_provider={provider_name}")
    trace(f"detector=ListToSetDetector detector_thresholds_applied=false configured_complexity_threshold={settings.detector_complexity_threshold} configured_loop_depth_threshold={settings.detector_loop_depth_threshold}")
    if mode == "live" and provider_name == "demo":
        raise RuntimeError("Demo generation is disabled in live mode; select GREENCODE_MODE=mock to use demo.")

    def _run_generation(req: GenerateRequest) -> CandidateResponse:
        """Use the canonical generation route and preserve provider failures."""
        from app.routers.generate import generate as _generate_candidate
        return _run_async(_generate_candidate(req))

    for idx, finding in enumerate(findings):
        trace(f"finding id={finding.finding_id} pattern={finding.rule_id} symbol={finding.symbol}")
        # Reject findings unless statically proven safe (withhold both unsafe and uncertain)
        if finding.safety.status != "safe":
            reasons = "; ".join(finding.safety.reasons) or finding.safety.status
            withheld_findings.append({"id": finding.finding_id, "reason": f"Safety check failed: {reasons}"})
            continue
        target_fn = next((node for node in ast.walk(ast.parse(code))
                          if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                          and node.name == finding.symbol), None)
        if target_fn is None or target_fn.end_lineno is None:
            withheld_findings.append({"id": finding.finding_id, "reason": f"No safe complete function range for {finding.symbol}; module-level candidates are not currently supported."})
            continue
        target_start = target_fn.lineno
        target_end = target_fn.end_lineno
        original_fragment = "\n".join(code.splitlines()[target_start - 1:target_end])
        pattern_id = finding.rule_id if finding.rule_id in ("PY-INDEX-001", *supported_rules.keys()) else "PY-MEM-001"
        valid_provider: Literal["demo", "groq", "ollama"] | None = (
            provider_name if provider_name in ("demo", "groq", "ollama") else None
        )
        req = GenerateRequest(
            opportunity_id=finding.finding_id,
            original_code=code,
            pattern=pattern_id,
            provider=valid_provider,
            target_start_line=target_start,
            target_end_line=target_end,
        )
        trace(f"generation_request pattern={req.pattern} provider={provider_name} target={target_start}-{target_end} original_chars={len(code)}")
        cand_resp: CandidateResponse | None = None
        try:
            cand_resp = _run_generation(req)
        except Exception as exc:
            reason = _safe_error_message(exc)
            trace(f"generation_failed provider={provider_name} reason={reason}")

        if cand_resp is None:
            withheld_findings.append({"id": finding.finding_id, "reason": f"{provider_name} generation failed and no fallback available."})
            continue

        trace(f"generation_response provider={cand_resp.provider} mode={mode} status={cand_resp.status} candidate_chars={len(cand_resp.optimized_code)} changed={bool(cand_resp.optimized_code.strip()) and cand_resp.optimized_code.strip() != original_fragment.strip()}")

        if cand_resp.refusal or cand_resp.status == "refused":
            withheld_findings.append({"id": finding.finding_id, "reason": f"Provider {provider_name} refused: {cand_resp.refusal or cand_resp.explanation}"})
            continue
        if cand_resp.status == "no_change":
            withheld_findings.append({"id": finding.finding_id, "reason": cand_resp.explanation or "No code transformation was generated."})
            continue
        if not cand_resp.optimized_code.strip():
            withheld_findings.append({"id": finding.finding_id, "reason": f"Provider {provider_name} returned an empty candidate."})
            continue
        if cand_resp.optimized_code.strip() == original_fragment.strip():
            withheld_findings.append({"id": finding.finding_id, "reason": f"Provider {provider_name} returned code unchanged."})
            continue

        patch_cand = PatchCandidate(
            original_source=code,
            optimized_snippet=cand_resp.optimized_code,
            file_path=filepath,
            start_line=target_start,
            end_line=target_end,
            candidate_id=cand_resp.candidate_id,
            opportunity_id=finding.finding_id,
        )

        try:
            reconstructed = reconstruct_patch(patch_cand)
            verif = verify_candidate_patch(patch_cand)
        except Exception as exc:
            withheld_findings.append({"id": finding.finding_id, "reason": f"Candidate verification failed: {_safe_error_message(exc)}"})
            continue
        trace(f"candidate_validation syntax={'passed' if not verif.checks or all(c.passed for c in verif.checks if c.check_name == 'syntax') else 'failed'} verification={verif.verification_passed} checks={[(c.check_name, c.passed, c.message) for c in verif.checks]}")
        if not verif.verification_passed or not reconstructed.patched_source.strip():
            reason = "; ".join(c.message for c in verif.checks if not c.passed) or "Generated candidate failed static verification."
            withheld_findings.append({"id": finding.finding_id, "reason": reason})
            continue

        # Format features from function metadata
        matched_fn = next((fn for fn in parsed.functions if fn.name == finding.symbol), None)
        total_lines = len(code.splitlines())
        from opportunity.scorer_v1 import score_opportunity
        feature_vector = matched_fn.to_member1_feature_vector(file_path=filepath) if matched_fn else None
        score = score_opportunity(finding, feature_vector)
        category_name = finding.category
        confidence_val = score.opportunity_score / 100.0

        # ── AIML: Augment confidence with ML model prediction ──────────────
        ml_confidence_kind_here = "rule_based"
        if _pipeline is not None and feature_vector is not None:
            try:
                aiml_vec = _to_aiml_vector(feature_vector)
                detect_resp = _pipeline.run(aiml_vec)
                if not detect_resp.safety_vetoed:
                    ml_prob = detect_resp.confidence.value
                    ml_confidence_kind_here = detect_resp.confidence_kind
                    # Use max(rule-score, ml-prob) so ML can only raise confidence
                    confidence_val = max(confidence_val, ml_prob)
                    trace(
                        f"aiml_candidate finding={finding.finding_id} "
                        f"confidence_kind={ml_confidence_kind_here} "
                        f"ml_prob={ml_prob:.4f} "
                        f"final_confidence={confidence_val:.4f}"
                    )
            except Exception as _ml_exc:
                trace(f"aiml_candidate_error finding={finding.finding_id} error={_ml_exc}")
        # ── AIML Model 2: Optimization Benefit Regression ──────────────
        predicted_improvement_pct: Optional[float] = None
        if _pipeline is not None and getattr(_pipeline.ml_model, "is_regressor_loaded", False):
            try:
                from features.runtime_features import extract_extended_feature_vector
                ext_vec = extract_extended_feature_vector(
                    original_code=code,
                    candidate_code=reconstructed.patched_source,
                    pattern=finding.rule_id,
                )
                predicted_improvement_pct = _pipeline.predict_benefit(ext_vec)
                trace(
                    f"aiml_benefit finding={finding.finding_id} "
                    f"predicted_runtime_improvement_pct={predicted_improvement_pct}%"
                )
            except Exception as _reg_exc:
                trace(f"aiml_benefit_error finding={finding.finding_id} error={_reg_exc}")

        features_dict = {
            "cyclomatic_complexity": matched_fn.cyclomatic_complexity if matched_fn else 1,
            "loop_depth": matched_fn.loop_depth if matched_fn else 1,
            "nested_loops": 1 if (matched_fn and matched_fn.has_nested_loops) else 0,
            "function_calls": 1,
            "memory_allocations": 1 if (matched_fn and matched_fn.large_alloc_in_loop) else 0,
            "io_operations": 0,
            "db_calls": 0,
            "code_size_loc": matched_fn.loc if matched_fn else total_lines,
            "repeated_computations": 1,
            "raw_ast_tokens": total_lines * 4,
        }

        reason_text = finding.description

        patch_dict: Dict[str, Any] = {
            "line_start": target_start,
            "line_end": target_end,
            "original_code": code,
            "optimized_code": reconstructed.patched_source,
            "explanation": cand_resp.explanation,
            "category": category_name,
            "confidence": confidence_val,
            "predicted_runtime_improvement_pct": predicted_improvement_pct,
            "provider": getattr(cand_resp, "provider", "demo"),
            "origin": getattr(cand_resp, "origin", "demo_template"),
            "generation_status": cand_resp.status,
            "provider_mode": mode,
        }

        opp_dict = {
            "id": finding.finding_id,
            "function_name": finding.symbol,
            "line_start": finding.range.start_line,
            "line_end": finding.range.end_line,
            "category": category_name,
            "priority": "HIGH" if score.bucket == "High" else "MEDIUM" if score.bucket == "Medium" else "LOW",
            "confidence": confidence_val,
            "predicted_runtime_improvement_pct": predicted_improvement_pct,
            "reason": reason_text,
            "features": features_dict,
            "patch": patch_dict,
            "unified_diff": reconstructed.unified_diff,
            "verification_passed": verif.verification_passed,
            "provider": cand_resp.provider,
            "origin": cand_resp.origin,
            "generation_status": cand_resp.status,
        }
        trace(f"candidate_to_extension changed={patch_dict['optimized_code'] != code} candidate_chars={len(patch_dict['optimized_code'])} verification={verif.verification_passed}")
        opportunities.append(opp_dict)

    # Do not create detector-only rows that masquerade as optimization candidates.
    if not opportunities:
        pass

    return {
        "status": "warning" if withheld_findings or (findings and not opportunities) else "success",
        "file": filepath,
        "message": "; ".join(f"{item['id']}: {item['reason']}" for item in withheld_findings) or None,
        "language": "Python",
        "summary": {
            "total_functions_analyzed": len(parsed.functions),
            "opportunities_found": len(opportunities),
        },
        "opportunities": opportunities,
        "detected_findings": finding_diagnostics(findings),
        "withheld_findings": withheld_findings,
        "all_features": [
            {
                "symbol": fn.name,
                "cyclomatic_complexity": fn.cyclomatic_complexity,
                "loop_depth": fn.loop_depth,
                "loc": fn.loc,
            }
            for fn in parsed.functions
        ],
    }


def cmd_analyze(args):
    """Analyzes a Python file for computational bottlenecks and candidate optimizations."""
    repo_path = resolve_greencode_path(args.backend_path, args.file)
    if not repo_path:
        print(json.dumps({
            "status": "error",
            "error_code": "BACKEND_NOT_FOUND",
            "message": "GreenCode AI backend package could not be located in workspace.",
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
            "message": f"Target file does not exist: {filepath}",
        }))
        return

    if args.stdin:
        code = sys.stdin.read()
    else:
        with open(filepath, "r", encoding="utf-8") as f:
            code = f.read()

    try:
        result = _analyze_code_content(repo_path, filepath, code)
        print(json.dumps(result))
    except Exception as e:
        print(json.dumps({
            "status": "error",
            "error_code": "ANALYSIS_ERROR",
            "message": f"Analysis failed: {_safe_error_message(e)}",
        }))


def cmd_scan_workspace(args):
    """Scans all Python files in a directory or workspace, detecting energy bottlenecks."""
    repo_path = resolve_greencode_path(args.backend_path, args.dir)
    if not repo_path:
        print(json.dumps({
            "status": "error",
            "error_code": "BACKEND_NOT_FOUND",
            "message": "GreenCode AI backend package could not be located in workspace or environment.",
        }))
        return

    target_dir = os.path.abspath(args.dir)
    if not os.path.exists(target_dir):
        print(json.dumps({
            "status": "error",
            "error_code": "DIR_NOT_FOUND",
            "message": f"Target directory does not exist: {target_dir}",
        }))
        return

    ignore_dirs = {
        ".git", ".svn", ".hg", "node_modules", "__pycache__",
        "venv", ".venv", "env", ".env", "dist", "build", ".eggs",
        ".tox", ".pytest_cache", ".mypy_cache", ".idea", ".vscode",
        "site-packages", "target", "bin", "obj",
    }

    files_report: Dict[str, Any] = {}
    skipped_files: Dict[str, str] = {}
    skipped_directories: Dict[str, str] = {}
    discovered_files = 0
    total_files = 0
    files_with_bottlenecks = 0
    total_opportunities = 0
    total_findings = 0
    files_with_suppressed_findings = 0
    files_with_analysis_warnings = 0
    files_with_errors = 0
    files_with_no_findings = 0

    for root, dirs, files in os.walk(target_dir):
        for dirname in list(dirs):
            if dirname.lower() in ignore_dirs or dirname.startswith("."):
                skipped_directories[os.path.join(root, dirname)] = "Ignored directory by workspace scan policy."
        dirs[:] = [d for d in dirs if d.lower() not in ignore_dirs and not d.startswith(".")]
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            filepath = os.path.abspath(os.path.join(root, f))
            discovered_files += 1
            if f.startswith("."):
                skipped_files[filepath] = "Hidden Python file."
                continue
            try:
                if os.path.getsize(filepath) > 2 * 1024 * 1024:
                    skipped_files[filepath] = "File exceeds the 2 MiB scan limit."
                    continue
            except OSError:
                skipped_files[filepath] = "File could not be accessed for size check."
                continue

            total_files += 1

            try:
                with open(filepath, "r", encoding="utf-8") as fp:
                    code = fp.read()

                res = _analyze_code_content(repo_path, filepath, code)
                def unique_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
                    seen = set()
                    unique = []
                    for row in rows:
                        key = (row.get("id"), row.get("pattern"), row.get("symbol"), row.get("start_line"), row.get("end_line"))
                        if key in seen:
                            continue
                        seen.add(key)
                        unique.append(row)
                    return unique

                opps = unique_rows(res.get("opportunities", []))
                findings = unique_rows(res.get("detected_findings", []))
                if opps:
                    files_with_bottlenecks += 1
                    total_opportunities += len(opps)
                total_findings += len(findings)
                if res.get("status") == "success" and not findings:
                    files_with_no_findings += 1
                if res.get("status") == "warning":
                    files_with_analysis_warnings += 1
                    if findings and not opps:
                        files_with_suppressed_findings += 1
                elif res.get("status") in {"error", "syntax_error"}:
                    files_with_errors += 1

                files_report[filepath] = {
                    "opportunities_count": len(opps),
                    "opportunities": opps,
                    "functions_analyzed": res.get("summary", {}).get("total_functions_analyzed", 0),
                    "analysis_status": res.get("status", "unknown"),
                    "analysis_message": res.get("message") or res.get("error_message"),
                    "detected_findings": findings,
                    "withheld_findings": res.get("withheld_findings", []),
                }
            except Exception as exc:
                files_with_errors += 1
                files_report[filepath] = {
                    "opportunities_count": 0,
                    "opportunities": [],
                    "functions_analyzed": 0,
                    "analysis_status": "error",
                    "analysis_message": _safe_error_message(exc),
                    "detected_findings": [],
                }

    result = {
        "status": "warning" if files_with_analysis_warnings or files_with_errors else "success",
        "root_dir": target_dir,
        "summary": {
            "total_files_analyzed": total_files,
            "total_python_files_discovered": discovered_files,
            "total_files_skipped": len(skipped_files),
            "files_with_no_findings": files_with_no_findings,
            "files_with_bottlenecks": files_with_bottlenecks,
            "total_opportunities": total_opportunities,
            "total_findings": total_findings,
            "files_with_suppressed_findings": files_with_suppressed_findings,
            "files_with_analysis_warnings": files_with_analysis_warnings,
            "files_with_errors": files_with_errors,
        },
        "files": files_report,
        "skipped_files": skipped_files,
        "skipped_directories": skipped_directories,
        "message": (
            f"Analysis reported {files_with_analysis_warnings} warning file(s) and {files_with_errors} error file(s); "
            f"{total_findings} finding(s) were detected, {files_with_suppressed_findings} file(s) had findings withheld."
            if files_with_analysis_warnings or files_with_errors else None
        ),
    }

    print(json.dumps(result))


def cmd_record_feedback(args):
    """Record consent-gated, privacy-preserving feedback; never invent metrics."""
    repo_path = resolve_greencode_path(args.backend_path)
    if not repo_path:
        print(json.dumps({"status": "error", "message": "Backend not found."}))
        return

    try:
        from app.config import settings
        from app.schemas.models import FeedbackRequest
        from feedback.logger import FeedbackLogger

        request = FeedbackRequest(
            candidate_id=args.candidate_id,
            opportunity_id=args.opportunity_id,
            decision=args.decision,
            consent=args.consent,
            pattern=args.pattern,
            score=args.score,
        )
        response = FeedbackLogger(settings=settings).log(request)
        print(json.dumps({"status": "success", "logged": response.logged, "message": response.message}))
    except Exception as exc:
        print(json.dumps({"status": "error", "logged": False, "message": _safe_error_message(exc)}))


def cmd_verify_candidate(args):
    """Delegate candidate verification to the canonical analysis CLI."""
    repo_path = resolve_greencode_path(args.backend_path, args.file)
    if not repo_path:
        print(json.dumps({"status": "error", "verification_passed": False, "message": "Backend not found."}))
        return
    try:
        payload = json.load(sys.stdin)
        with tempfile.TemporaryDirectory(prefix="greencode_bridge_verify_") as tmp:
            original = os.path.join(tmp, os.path.basename(args.file) or "candidate.py")
            with open(original, "w", encoding="utf-8") as source_file:
                source_file.write(payload["original_source"])
            command = [sys.executable, "-m", "services.analysis.cli", "verify", "--file", original,
                       "--stdin", "--start-line", str(int(payload["start_line"])), "--end-line", str(int(payload["end_line"]))]
            for key, flag in (("candidate_id", "--candidate-id"), ("opportunity_id", "--opportunity-id")):
                if payload.get(key): command.extend([flag, str(payload[key])])
            completed = subprocess.run(command, input=payload["optimized_snippet"], text=True, capture_output=True, cwd=repo_path)
            print(completed.stdout if completed.stdout.strip() else json.dumps({"status":"error", "verification_passed":False, "message":completed.stderr or "Analysis CLI returned no output."}))
    except Exception as exc:
        print(json.dumps({"status": "error", "verification_passed": False, "message": _safe_error_message(exc)}))


def cmd_benchmark_candidates(args):
    """Delegate candidate comparison to services.analysis.cli benchmark."""
    repo_path = resolve_greencode_path(args.backend_path)
    if not repo_path:
        print(json.dumps({"status":"error", "message":"Backend not found."})); return
    try:
        payload = json.load(sys.stdin)
        with tempfile.TemporaryDirectory(prefix="greencode_bridge_benchmark_") as tmp:
            original, optimized = os.path.join(tmp,"original.py"), os.path.join(tmp,"optimized.py")
            for target,key in ((original,"original_source"),(optimized,"optimized_source")):
                with open(target,"w",encoding="utf-8") as f: f.write(payload[key])
            command=[sys.executable,"-m","services.analysis.cli","benchmark","--original",original,"--optimized",optimized,
                     "--iterations",str(payload.get("iterations",5)),"--warmup",str(payload.get("warmup_runs",1))]
            for key,flag in (("cpu_tdp_watts","--cpu-power"),("cpu_idle_watts","--cpu-idle-power"),
                             ("memory_power_watts_per_gb","--ram-power-per-gb"),("grid_preset","--grid-preset")):
                if payload.get(key) is not None: command.extend([flag,str(payload[key])])
            result=subprocess.run(command,text=True,capture_output=True,cwd=repo_path)
            if result.returncode != 0:
                try:
                    failure_payload = json.loads(result.stdout) if result.stdout.strip() else {}
                except json.JSONDecodeError:
                    failure_payload = {}
                failure_payload.update({
                    "status": "error",
                    "message": result.stderr.strip() or failure_payload.get("comparison_summary") or f"Analysis CLI exited with status {result.returncode}.",
                    "cli_exit_code": result.returncode,
                })
                print(json.dumps(failure_payload))
            elif result.stdout.strip():
                print(result.stdout)
            else:
                print(json.dumps({"status":"error","message":result.stderr or f"Analysis CLI returned no output (exit {result.returncode})."}))
    except Exception as exc:
        print(json.dumps({"status":"error","message":_safe_error_message(exc)}))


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
    fb_parser.add_argument("--decision", type=str, required=True, choices=["accept", "reject"])
    fb_parser.add_argument("--candidate-id", required=True)
    fb_parser.add_argument("--opportunity-id", required=True)
    fb_parser.add_argument("--pattern", default=None)
    fb_parser.add_argument("--score", type=float, default=None)
    fb_parser.add_argument("--consent", action="store_true")

    verify_parser = subparsers.add_parser("verify-candidate", help="Re-run candidate safety and syntax verification")
    verify_parser.add_argument("--file", required=True)
    verify_parser.add_argument("--stdin", action="store_true", required=True)

    benchmark_parser = subparsers.add_parser("benchmark-candidates", help="Benchmark via canonical analysis CLI")
    benchmark_parser.add_argument("--stdin", action="store_true", required=True)

    args = parser.parse_args()

    if args.command == "check-env":
        cmd_check_env(args)
    elif args.command == "analyze":
        cmd_analyze(args)
    elif args.command == "scan-workspace":
        cmd_scan_workspace(args)
    elif args.command == "record-feedback":
        cmd_record_feedback(args)
    elif args.command == "verify-candidate":
        cmd_verify_candidate(args)
    elif args.command == "benchmark-candidates":
        cmd_benchmark_candidates(args)
    else:
        parser.print_help(sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s %(message)s")
    main()
