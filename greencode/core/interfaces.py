"""
Abstract Interfaces for GreenCode AI Components
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from greencode.core.types import (
    CodeFeatureVector,
    DetectionResult,
    CandidatePatch,
    TestResult,
    BenchmarkMetrics,
    EnergyEstimate,
    CarbonEstimate,
    VerifiedCandidate,
)


class LanguageAdapter(ABC):
    """Extensible Interface for Language Parsers and Adapters"""

    @property
    @abstractmethod
    def language_name(self) -> str:
        pass

    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        pass

    @abstractmethod
    def detect_language(self, filepath: str) -> bool:
        pass

    @abstractmethod
    def parse_ast(self, code: str) -> Any:
        pass

    @abstractmethod
    def extract_features(self, filepath: str, code: str) -> List[CodeFeatureVector]:
        pass

    @abstractmethod
    def validate_syntax(self, code: str) -> bool:
        pass


class OptimizationDetector(ABC):
    """ML Optimization Opportunity Detector Interface"""

    @abstractmethod
    def predict_opportunity(self, features: CodeFeatureVector) -> DetectionResult:
        pass


class AIProvider(ABC):
    """Provider-agnostic interface for AI/LLM Code Generation engines"""

    @abstractmethod
    def generate_optimization(
        self,
        filepath: str,
        original_code: str,
        features: CodeFeatureVector,
        detection: DetectionResult,
    ) -> CandidatePatch:
        pass

    @abstractmethod
    def explain_optimization(self, original_code: str, optimized_code: str) -> str:
        pass


class VerificationEngine(ABC):
    """Sandbox and Test Validation Interface"""

    @abstractmethod
    def verify_candidate(
        self,
        repo_path: str,
        rel_filepath: str,
        original_code: str,
        candidate_patch: CandidatePatch,
        test_command: str,
    ) -> TestResult:
        pass


class BenchmarkEngine(ABC):
    """Empirical Measurement Interface"""

    @abstractmethod
    def benchmark(
        self,
        command_or_script: str,
        iterations: int = 5,
        cwd: Optional[str] = None,
    ) -> BenchmarkMetrics:
        pass


class EnergyEstimator(ABC):
    """Software Carbon Intensity (SCI) aligned Energy Estimator Interface"""

    @abstractmethod
    def estimate_energy(self, metrics: BenchmarkMetrics) -> EnergyEstimate:
        pass


class CarbonEstimator(ABC):
    """Operational Carbon Estimator Interface"""

    @abstractmethod
    def estimate_carbon(
        self,
        energy: EnergyEstimate,
        location_grid_intensity: float = 475.0,  # gCO2eq/kWh global average fallback
    ) -> CarbonEstimate:
        pass


class OptimizationRanker(ABC):
    """ML/Scoring Candidate Ranking Interface"""

    @abstractmethod
    def rank_candidates(
        self, candidates: List[VerifiedCandidate]
    ) -> List[VerifiedCandidate]:
        pass
