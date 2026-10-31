"""
Abstract base class for language adapters in GreenCode AI.
Enables clean extensibility for additional languages (JS/TS, Java, SQL, etc.) in later phases.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List, Optional
from services.analysis.schemas import AnalysisFinding, CodeFeatureVector


class BaseLanguageAdapter(ABC):
    """Abstract interface defining required capabilities for any language adapter."""

    @property
    @abstractmethod
    def language_name(self) -> str:
        """Human-readable language identifier, e.g. 'Python'."""
        pass

    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        """List of file extensions supported, e.g. ['.py']."""
        pass

    @abstractmethod
    def can_adapt(self, file_path: str) -> bool:
        """Determines if the file path matches this adapter's domain."""
        pass

    @abstractmethod
    def parse_file(self, file_path: str) -> Any:
        """Parses source file from disk, respecting file encoding."""
        pass

    @abstractmethod
    def parse_string(self, source_code: str, file_path: str = "<string>") -> Any:
        """Parses in-memory source string."""
        pass

