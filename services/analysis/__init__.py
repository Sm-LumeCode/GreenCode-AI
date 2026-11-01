"""
GreenCode AI - Member 2: Code Analysis, Verification, Benchmarking, and Energy/Carbon Estimation Engine
Package: services.analysis
"""
import sys
from pathlib import Path

_repo_root = str(Path(__file__).resolve().parent.parent.parent)
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

__version__ = "0.4.0"

from services.analysis.benchmarking.engine import BenchmarkEngine
from services.analysis.energy import EnergyEstimator
from services.analysis.verification import (
    reconstruct_patch,
    run_tests_isolated,
    validate_patch,
    verify_candidate_patch,
)

__all__ = [
    "BenchmarkEngine",
    "EnergyEstimator",
    "reconstruct_patch",
    "validate_patch",
    "run_tests_isolated",
    "verify_candidate_patch",
]
