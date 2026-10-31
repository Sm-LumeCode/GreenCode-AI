"""
Abstract base class for static code optimization detectors.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List
from services.analysis.language_adapters.python_adapter import ParsedModule
from services.analysis.schemas import AnalysisFinding, OptimizationCategory


class BaseDetector(ABC):
    """Abstract interface for all static AST rule detectors."""

    @property
    @abstractmethod
    def rule_id(self) -> str:
        """Unique identifier for this detector rule, e.g. 'R-LOOP-LIST-MEMBERSHIP'."""
        pass

    @property
    @abstractmethod
    def category(self) -> OptimizationCategory:
        """Category of optimization, e.g. 'REPEATED_COMPUTATION'."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable explanation of what this detector seeks."""
        pass

    @abstractmethod
    def detect(self, parsed_module: ParsedModule) -> List[AnalysisFinding]:
        """Analyzes a parsed module and returns any identified opportunities with safety reports."""
        pass

