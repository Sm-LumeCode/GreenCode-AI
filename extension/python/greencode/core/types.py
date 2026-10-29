"""
Core Data Types & Structs for GreenCode AI
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any


class Priority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class OptimizationCategory(str, Enum):
    REPEATED_COMPUTATION = "REPEATED_COMPUTATION"
    INEFFICIENT_LOOP = "INEFFICIENT_LOOP"
    ALGORITHMIC_COMPLEXITY = "ALGORITHMIC_COMPLEXITY"
    EXCESSIVE_ALLOCATION = "EXCESSIVE_ALLOCATION"
    REDUNDANT_IO = "REDUNDANT_IO"
    N_PLUS_ONE_QUERY = "N_PLUS_ONE_QUERY"
    GENERAL = "GENERAL"


@dataclass
class CodeFeatureVector:
    filepath: str
    function_name: str
    line_start: int
    line_end: int
    cyclomatic_complexity: int
    loop_depth: int
    nested_loops: int
    function_calls: int
    memory_allocations: int
    io_operations: int
    db_calls: int
    code_size_loc: int
    repeated_computations: int
    raw_ast_tokens: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cyclomatic_complexity": self.cyclomatic_complexity,
            "loop_depth": self.loop_depth,
            "nested_loops": self.nested_loops,
            "function_calls": self.function_calls,
            "memory_allocations": self.memory_allocations,
            "io_operations": self.io_operations,
            "db_calls": self.db_calls,
            "code_size_loc": self.code_size_loc,
            "repeated_computations": self.repeated_computations,
            "raw_ast_tokens": self.raw_ast_tokens,
        }


@dataclass
class DetectionResult:
    has_opportunity: bool
    category: OptimizationCategory
    priority: Priority
    confidence: float
    reason: str


@dataclass
class CandidatePatch:
    filepath: str
    line_start: int
    line_end: int
    original_code: str
    optimized_code: str
    explanation: str
    optimization_category: OptimizationCategory
    confidence: float


@dataclass
class TestResult:
    passed: bool
    total_tests: int
    passed_tests: int
    failed_tests: int
    output: str


@dataclass
class BenchmarkMetrics:
    median_time_ms: float
    cpu_percent: float
    peak_memory_mb: float
    runs: int


@dataclass
class EnergyEstimate:
    energy_joules: float
    energy_kwh: float
    is_estimated: bool = True
    methodology: str = "TDP-scaled CPU & Memory model (SCI aligned)"


@dataclass
class CarbonEstimate:
    carbon_g_co2: float
    grid_intensity_g_kwh: float
    is_estimated: bool = True


@dataclass
class VerifiedCandidate:
    candidate: CandidatePatch
    test_result: TestResult
    original_metrics: BenchmarkMetrics
    optimized_metrics: BenchmarkMetrics
    original_energy: EnergyEstimate
    optimized_energy: EnergyEstimate
    original_carbon: CarbonEstimate
    optimized_carbon: CarbonEstimate
    runtime_diff_pct: float
    energy_diff_pct: float
    carbon_diff_pct: float
    rank_score: float = 0.0
    accepted: Optional[bool] = None
