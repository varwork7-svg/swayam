from __future__ import annotations

from abc import ABC, abstractmethod

from app.ai.severity.schemas import SeverityAnalysisRequest, SeverityAnalysisResult


class BaseSeverityAnalyzer(ABC):
    """Abstract interface for emergency incident severity analyzers."""

    @abstractmethod
    def analyze_severity(self, request: SeverityAnalysisRequest) -> SeverityAnalysisResult:
        """Analyze incident information and return an advisory severity recommendation.

        Guarantees:
        - Never raises unhandled exceptions that could interrupt incident reporting.
        - Returns a fully structured SeverityAnalysisResult with fallback on any internal error.
        """
        raise NotImplementedError
