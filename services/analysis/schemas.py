"""
Pydantic v2 schemas for GreenCode AI - Member 2 (Analysis & Verification Engine).

Defines structured contracts for:
- Source positions and ranges (1-based AST and 0-based VS Code LSP offsets)
- Static analysis findings
- Conservative safety reports
- Verification and provenance statuses
- Feature vectors for Member 1 interoperability
"""
from __future__ import annotations

from typing import Annotated, Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

# ─────────────────────────────────────────────────────────────
#  Core Status & Provenance Enums
# ─────────────────────────────────────────────────────────────

VerificationStatus = Literal["passed", "failed", "unavailable", "not_run"]
ValueKind = Literal["measured", "estimated", "predicted", "unavailable"]
SafetyStatus = Literal["safe", "unsafe", "uncertain"]

OptimizationCategory = Literal[
    "REPEATED_COMPUTATION",
    "INEFFICIENT_LOOP",
    "ALGORITHMIC_COMPLEXITY",
    "EXCESSIVE_ALLOCATION",
    "REDUNDANT_IO",
    "GENERAL",
]


# ─────────────────────────────────────────────────────────────
#  Coordinates and Source Ranges
# ─────────────────────────────────────────────────────────────

class SourcePosition(BaseModel):
    """Human-readable / AST 1-based source position."""
    line: Annotated[int, Field(ge=1, description="1-based line number")]
    column: Annotated[int, Field(ge=1, description="1-based Unicode character column")]


class VSCodePosition(BaseModel):
    """0-based UTF-16 code unit position conforming to Language Server Protocol."""
    line: Annotated[int, Field(ge=0, description="0-based line index")]
    character: Annotated[int, Field(ge=0, description="0-based UTF-16 code unit offset")]


class SourceRange(BaseModel):
    """Complete coordinate range spanning start and end positions."""
    start_line: int = Field(..., ge=1, description="1-based start line")
    start_col: int = Field(..., ge=1, description="1-based start character column")
    end_line: int = Field(..., ge=1, description="1-based end line")
    end_col: int = Field(..., ge=1, description="1-based end character column")
    vscode_start: VSCodePosition = Field(..., description="0-based UTF-16 LSP start position")
    vscode_end: VSCodePosition = Field(..., description="0-based UTF-16 LSP end position")

    def to_lsp_dict(self) -> Dict[str, Any]:
        """Returns standard LSP Range dict format."""
        return {
            "start": {"line": self.vscode_start.line, "character": self.vscode_start.character},
            "end": {"line": self.vscode_end.line, "character": self.vscode_end.character},
        }


# ─────────────────────────────────────────────────────────────
#  Safety Reporting
# ─────────────────────────────────────────────────────────────

class SafetyReport(BaseModel):
    """
    Conservative safety evaluation for an optimization opportunity.
    Under the Uncertainty Principle, an opportunity is labeled 'safe' only when
    invariance and correctness can be statically guaranteed.
    """
    is_safe: bool = Field(
        ...,
        description="True ONLY if statically proven safe; False if unsafe or uncertain."
    )
    status: SafetyStatus = Field(
        ...,
        description="'safe' (proven), 'unsafe' (proven harmful/broken), or 'uncertain' (unproven)."
    )
    reasons: List[str] = Field(
        default_factory=list,
        description="Detailed explanations of hazards, violations, or uncertainty."
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description="Explicit assumptions required for this optimization to hold."
    )


# ─────────────────────────────────────────────────────────────
#  Analysis Findings
# ─────────────────────────────────────────────────────────────

class AnalysisFinding(BaseModel):
    """A detected optimization opportunity with exact range and safety analysis."""
    finding_id: str = Field(..., description="Unique stable finding identifier")
    file_path: str = Field(..., description="Target file path")
    symbol: str = Field(..., description="Function, method, or '<module>' enclosing this finding")
    language: str = Field(default="python", description="Programming language")
    rule_id: str = Field(..., description="Detector rule identifier (e.g. R-LOOP-LIST-MEMBERSHIP)")
    category: OptimizationCategory = Field(default="REPEATED_COMPUTATION")
    range: SourceRange = Field(..., description="Exact source range")
    snippet: str = Field(..., description="Original source code snippet")
    description: str = Field(..., description="Human-readable explanation of opportunity")
    safety: SafetyReport = Field(..., description="Conservative safety analysis report")
    features: Optional[Dict[str, Any]] = Field(
        default=None,
        description="AST feature vector metrics forwarded to Member 1"
    )


class AnalysisSummary(BaseModel):
    """Summary counts for a file or workspace analysis run."""
    total_functions_analyzed: int = Field(default=0, ge=0)
    opportunities_found: int = Field(default=0, ge=0)
    safe_opportunities: int = Field(default=0, ge=0)
    uncertain_opportunities: int = Field(default=0, ge=0)
    unsafe_opportunities: int = Field(default=0, ge=0)


class FileAnalysisResponse(BaseModel):
    """Top-level JSON payload returned by analysis CLI / service."""
    status: Literal["success", "error", "syntax_error"] = "success"
    file_path: str = Field(..., description="Target analyzed file path")
    language: str = Field(default="python")
    summary: AnalysisSummary = Field(default_factory=AnalysisSummary)
    findings: List[AnalysisFinding] = Field(default_factory=list)
    error_message: Optional[str] = Field(default=None, description="Error detail if status != success")


# ─────────────────────────────────────────────────────────────
#  Member 1 Compatible Code Feature Vector
# ─────────────────────────────────────────────────────────────

class Member1SourceRange(BaseModel):
    start_line: int
    end_line: int


class CodeFeatureVector(BaseModel):
    """
    AST feature vector strictly matching Member 1's expected Pydantic schema
    in services/ai-ml/app/schemas/models.py for seamless POST /detect integration.
    """
    file_path: str
    symbol: str
    language: str = "python"
    cyclomatic_complexity: Annotated[int, Field(ge=0)]
    loop_depth: Annotated[int, Field(ge=0)]
    has_nested_loops: bool
    repeated_calls_in_loop: bool
    large_alloc_in_loop: bool
    has_unsafe_eval: bool
    has_side_effects: bool
    loc: Annotated[int, Field(ge=0)]
    source_range: Member1SourceRange


# ─────────────────────────────────────────────────────────────
#  Milestone 2: Benchmarking & Measurement Schemas
# ─────────────────────────────────────────────────────────────

BenchmarkStatus = Literal["success", "syntax_error", "runtime_error", "timeout", "output_limit_exceeded", "failed"]


class ExecutionTimingStats(BaseModel):
    """
    Empirical timing statistics across multiple benchmark iterations.
    All durations are reported in milliseconds (ms) with microsecond precision.
    """
    mean_ms: float = Field(..., ge=0.0, description="Arithmetic mean execution time in ms")
    median_ms: float = Field(..., ge=0.0, description="Median execution time in ms")
    min_ms: float = Field(..., ge=0.0, description="Fastest iteration time in ms")
    max_ms: float = Field(..., ge=0.0, description="Slowest iteration time in ms")
    std_dev_ms: float = Field(..., ge=0.0, description="Sample standard deviation in ms (0.0 if runs < 2)")
    iterations: int = Field(..., ge=1, description="Number of executed measured repetitions")
    raw_times_ms: List[float] = Field(default_factory=list, description="Per-iteration execution times in ms")


class ResourceUsageStats(BaseModel):
    """
    Measured CPU and memory resource consumption metrics.
    If a metric cannot be reliably sampled or is unavailable, its status
    is marked 'unavailable' and the numeric value is None, adhering strictly
    to GreenCode AI defensible measurement rules.
    """
    peak_memory_mb: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Peak Resident Set Size (RSS) in megabytes (MB), or None if unavailable"
    )
    memory_status: ValueKind = Field(
        default="unavailable",
        description="'measured' if sampled reliably via OS APIs, 'unavailable' otherwise"
    )
    cpu_percent: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Average CPU utilization percent during execution, or None if unavailable"
    )
    cpu_status: ValueKind = Field(
        default="unavailable",
        description="'measured' if sampled reliably via OS APIs, 'unavailable' otherwise"
    )


# ─────────────────────────────────────────────────────────────
#  Milestone 3: Energy Consumption & Carbon Emission Schemas
# ─────────────────────────────────────────────────────────────

EnergyMethod = Literal["measured", "model_based", "unavailable"]


class PowerModelConfig(BaseModel):
    """
    Explicit hardware power configuration for model-based energy estimation.
    All power parameters are expressed in Watts (W).
    """
    cpu_tdp_watts: float = Field(..., gt=0.0, description="CPU Thermal Design Power (TDP) or max active power in Watts")
    cpu_idle_watts: float = Field(default=0.0, ge=0.0, description="Baseline idle CPU power in Watts")
    memory_power_watts_per_gb: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Memory power factor in Watts per GB of allocated RAM (e.g. 0.3725 W/GB for DDR4)"
    )

    def validate_power_levels(self) -> None:
        if self.cpu_idle_watts > self.cpu_tdp_watts:
            raise ValueError(
                f"cpu_idle_watts ({self.cpu_idle_watts}W) cannot exceed cpu_tdp_watts ({self.cpu_tdp_watts}W)."
            )


class CarbonIntensityProvenance(BaseModel):
    """
    Mandatory provenance metadata for grid carbon intensity.
    Strictly forbids undocumented, universal, or fabricated emissions calculations.
    """
    source: str = Field(..., min_length=1, description="Data source authority or publication (e.g. 'IEA PVPS 2023', 'EPA eGRID 2022')")
    region: str = Field(..., min_length=1, description="Geographic grid region code or name (e.g. 'US (National Average)', 'CAMX', 'DE')")
    applicable_period: str = Field(..., min_length=1, description="Applicable year or date period (e.g. '2022', '2023')")
    metric: Literal["CO2e", "CO2"] = Field(
        default="CO2e",
        description="Greenhouse gas accounting metric: 'CO2e' (full CO2 equivalent) or 'CO2' (carbon dioxide only)."
    )
    description: Optional[str] = Field(default=None, description="Optional notes on methodology or emission factors")


class CarbonIntensityConfig(BaseModel):
    """
    Grid carbon intensity configuration with required provenance.
    """
    intensity_g_per_kwh: float = Field(
        ...,
        gt=0.0,
        description="Carbon intensity in grams of emissions (gCO2 or gCO2e, as indicated by provenance.metric) per kWh"
    )
    provenance: CarbonIntensityProvenance = Field(..., description="Mandatory provenance metadata")


class EnergyConsumption(BaseModel):
    """
    Energy consumption report in Joules and kilowatt-hours (kWh).
    Defensibly distinguishes actual hardware measurements from model estimates.
    """
    status: ValueKind = Field(
        ...,
        description="'measured' for direct hardware readings, 'estimated' for power-model estimates, 'unavailable' if required data missing"
    )
    method: EnergyMethod = Field(
        ...,
        description="'measured', 'model_based', or 'unavailable'"
    )
    joules: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Total energy consumed in Joules (J), or None if unavailable"
    )
    kwh: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Total energy consumed in kilowatt-hours (kWh), or None if unavailable"
    )
    cpu_joules: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Energy attributable to CPU in Joules (None for measured totals or when unavailable)"
    )
    memory_joules: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Energy attributable to memory/DRAM in Joules (None if unavailable)"
    )
    duration_seconds: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Execution duration used for energy calculation in seconds"
    )
    explanation: Optional[str] = Field(
        default=None,
        description="Explanation of calculation methodology or reason why energy is unavailable"
    )


class CarbonEmission(BaseModel):
    """
    Estimated carbon emissions resulting from energy consumption.
    Emissions are in grams CO2/CO2e (gCO2/gCO2e) and kilograms CO2/CO2e (kgCO2/kgCO2e).
    """
    status: ValueKind = Field(
        ...,
        description="'estimated' if calculated from valid energy and provenance-backed intensity; 'unavailable' otherwise"
    )
    metric: Literal["CO2e", "CO2"] = Field(
        default="CO2e",
        description="Greenhouse gas accounting metric: 'CO2e' (full CO2 equivalent) or 'CO2' (carbon dioxide only)"
    )
    g_co2e: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Total emissions in grams (gCO2e or gCO2 depending on metric)"
    )
    kg_co2e: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Total emissions in kilograms (kgCO2e or kgCO2 depending on metric)"
    )
    grid_intensity: Optional[CarbonIntensityConfig] = Field(
        default=None,
        description="Grid intensity configuration and provenance used for calculation"
    )
    explanation: Optional[str] = Field(
        default=None,
        description="Explanation of emission calculation or reason why carbon is unavailable"
    )


class EnergyComparison(BaseModel):
    """
    Comparative energy consumption analysis between original and optimized implementations.
    Savings are calculated ONLY when both measurements are valid and comparable.
    """
    is_valid_comparison: bool = Field(
        ...,
        description="True only if both original and optimized runs have valid energy measurements"
    )
    original_energy: EnergyConsumption = Field(..., description="Energy consumed by original code")
    optimized_energy: EnergyConsumption = Field(..., description="Energy consumed by optimized code")
    energy_savings_joules: Optional[float] = Field(
        default=None,
        description="Absolute energy saved: original.joules - optimized.joules (positive = reduction)"
    )
    energy_savings_kwh: Optional[float] = Field(
        default=None,
        description="Absolute energy saved in kWh (positive = reduction)"
    )
    energy_savings_percent: Optional[float] = Field(
        default=None,
        description="Percentage reduction in energy: ((orig - opt) / orig) * 100"
    )
    comparison_summary: str = Field(
        ...,
        description="Human-readable synthesis of energy comparison"
    )


class CarbonComparison(BaseModel):
    """
    Comparative carbon emissions analysis between original and optimized implementations.
    Savings are calculated ONLY when both carbon estimates are valid and compatible.
    """
    is_valid_comparison: bool = Field(
        ...,
        description="True only if both original and optimized runs have valid carbon emissions"
    )
    original_carbon: CarbonEmission = Field(..., description="Carbon emissions from original code")
    optimized_carbon: CarbonEmission = Field(..., description="Carbon emissions from optimized code")
    carbon_savings_gco2e: Optional[float] = Field(
        default=None,
        description="Absolute carbon saved in grams (gCO2e or gCO2 matching candidates' metric): original - optimized"
    )
    carbon_savings_kgco2e: Optional[float] = Field(
        default=None,
        description="Absolute carbon saved in kilograms (kgCO2e or kgCO2 matching candidates' metric)"
    )
    carbon_savings_percent: Optional[float] = Field(
        default=None,
        description="Percentage reduction in carbon emissions: ((orig - opt) / orig) * 100"
    )
    comparison_summary: str = Field(
        ...,
        description="Human-readable synthesis of carbon comparison"
    )


class BenchmarkRunResult(BaseModel):
    """
    Results of a benchmark execution for a single code candidate (original or optimized).
    """
    status: BenchmarkStatus = Field(..., description="Run status ('success', 'syntax_error', 'runtime_error', 'timeout', 'failed')")
    timing: Optional[ExecutionTimingStats] = Field(default=None, description="Timing statistics if execution succeeded")
    resources: Optional[ResourceUsageStats] = Field(default=None, description="Resource consumption metrics")
    energy: Optional[EnergyConsumption] = Field(default=None, description="Energy consumption metrics if calculated")
    carbon: Optional[CarbonEmission] = Field(default=None, description="Carbon emission metrics if calculated")
    iterations_requested: int = Field(default=5, ge=1, description="Configured measured iterations")
    iterations_completed: int = Field(default=0, ge=0, description="Successfully completed iterations")
    warmup_runs: int = Field(default=1, ge=0, description="Unmeasured warmup repetitions performed")
    exit_code: Optional[int] = Field(default=None, description="Process return code if run was attempted")
    error_message: Optional[str] = Field(default=None, description="Detailed error message if run was unsuccessful")
    stdout_snippet: Optional[str] = Field(default=None, description="Truncated stdout snippet (max 2KB)")
    stderr_snippet: Optional[str] = Field(default=None, description="Truncated stderr snippet (max 2KB)")


class BenchmarkComparison(BaseModel):
    """
    Comparative performance analysis between original and optimized implementations.
    Speedup and percentage improvements are calculated ONLY when both runs are valid.
    """
    status: Literal["completed", "incomplete", "failed"] = "completed"
    is_valid_comparison: bool = Field(
        ...,
        description="True only if both original and optimized runs succeeded without syntax/runtime errors or timeouts."
    )
    original: BenchmarkRunResult = Field(..., description="Benchmark result for original code")
    optimized: BenchmarkRunResult = Field(..., description="Benchmark result for optimized code")
    speedup: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="original.median_time_ms / optimized.median_time_ms (e.g. 2.5 means 2.5x as fast)"
    )
    time_improvement_percent: Optional[float] = Field(
        default=None,
        description="Percentage reduction in execution time: ((orig - opt) / orig) * 100. Positive indicates speedup."
    )
    memory_improvement_percent: Optional[float] = Field(
        default=None,
        description="Percentage reduction in peak memory: ((orig - opt) / orig) * 100 (None if memory unavailable)."
    )
    energy_comparison: Optional[EnergyComparison] = Field(
        default=None,
        description="Comparative energy consumption analysis if evaluated."
    )
    carbon_comparison: Optional[CarbonComparison] = Field(
        default=None,
        description="Comparative carbon emissions analysis if evaluated."
    )
    comparison_summary: str = Field(
        ...,
        description="Human-readable synthesis of comparison results, speedup, and validity."
    )


# ─────────────────────────────────────────────────────────────
#  Milestone 4: Candidate Verification & Patch Validation Schemas
# ─────────────────────────────────────────────────────────────

CheckSeverity = Literal["error", "warning", "info"]


class PatchCandidate(BaseModel):
    """Input payload representing an optimization candidate to verify."""
    original_source: str = Field(..., description="Complete original source code of the file")
    optimized_snippet: str = Field(..., description="Optimized code snippet (function or block level)")
    file_path: str = Field(default="candidate.py", description="Target file path (for diagnostics and reporting)")
    start_line: int = Field(..., ge=1, description="1-based inclusive start line of code being replaced")
    end_line: int = Field(..., ge=1, description="1-based inclusive end line of code being replaced")
    language: str = Field(default="python", description="Programming language of candidate")
    candidate_id: Optional[str] = Field(default=None, description="Optional candidate identifier from Member 1")
    opportunity_id: Optional[str] = Field(default=None, description="Optional opportunity identifier from Member 1")


class ReconstructedPatch(BaseModel):
    """
    Result of safely reconstructing a complete patched file from an original source
    and a function/block-level optimization snippet.
    """
    patched_source: str = Field(..., description="Reconstructed complete file content with patch applied")
    original_source: str = Field(..., description="Preserved complete original file content")
    original_fragment: str = Field(..., description="Extracted lines that were replaced from original source")
    optimized_snippet: str = Field(..., description="Optimized snippet as supplied")
    start_line: int = Field(..., ge=1, description="1-based inclusive start line")
    end_line: int = Field(..., ge=1, description="1-based inclusive end line")
    unified_diff: Optional[str] = Field(default=None, description="Standard unified diff between original and patched source")


class VerificationCheck(BaseModel):
    """Detailed result of an individual verification or safety check."""
    check_name: str = Field(..., description="Unique check identifier, e.g. 'snippet_syntax', 'full_file_syntax'")
    passed: bool = Field(..., description="Whether this check passed")
    message: str = Field(..., description="Explanation of check outcome or violation details")
    severity: CheckSeverity = Field(default="error", description="Severity level: 'error', 'warning', or 'info'")


class TestExecutionResult(BaseModel):
    """Results from executing an isolated test command against the patched code."""
    status: Literal["passed", "failed", "timeout", "output_limit_exceeded", "error"] = Field(
        ..., description="Execution status of isolated verification tests"
    )
    exit_code: Optional[int] = Field(default=None, description="Process exit code if run was attempted")
    stdout_snippet: Optional[str] = Field(default=None, description="Captured stdout from test command (truncated)")
    stderr_snippet: Optional[str] = Field(default=None, description="Captured stderr from test command (truncated)")
    duration_seconds: Optional[float] = Field(default=None, ge=0.0, description="Test run duration in seconds")
    error_message: Optional[str] = Field(default=None, description="Error detail if execution encountered errors")


class VerificationResult(BaseModel):
    """
    Aggregate verification result for an optimization candidate patch.
    Integrates seamlessly with Member 1's /rank Gate 2 ('verification_passed')
    and Member 3's UI diff viewer.
    """
    status: VerificationStatus = Field(
        ..., description="'passed' if all error-severity checks pass, 'failed' otherwise"
    )
    verification_passed: bool = Field(
        ..., description="Direct boolean flag consumed by Member 1 POST /rank Gate 2"
    )
    checks: List[VerificationCheck] = Field(default_factory=list, description="List of performed verification checks")
    reconstructed_patch: Optional[ReconstructedPatch] = Field(
        default=None, description="Reconstructed patch details if reconstruction succeeded"
    )
    test_execution: Optional[TestExecutionResult] = Field(
        default=None, description="Isolated test execution results if tests were executed"
    )
    limitations: List[str] = Field(
        default_factory=list,
        description="Explicit limitations of static verification (e.g. inability to guarantee semantic equivalence)"
    )
    candidate_id: Optional[str] = Field(default=None, description="Echoed candidate identifier")
    opportunity_id: Optional[str] = Field(default=None, description="Echoed opportunity identifier")



