from __future__ import annotations

import logging
from functools import lru_cache

from app.ai.schemas import AIStatus
from app.ai.severity.base import BaseSeverityAnalyzer
from app.ai.severity.gemini_analyzer import GeminiSeverityAnalyzer
from app.ai.severity.rule_based import RuleBasedSeverityAnalyzer
from app.ai.severity.schemas import (
    SeverityAnalysisRequest,
    SeverityAnalysisResult,
    SeverityAnalysisSource,
)
from app.core.config import settings
from app.models.enums import IncidentSeverity

logger = logging.getLogger("app.ai.severity.hybrid")


class HybridSeverityAnalyzer(BaseSeverityAnalyzer):
    """Local-first hybrid severity analyzer with Gemini intelligence and deterministic safety overrides."""

    def __init__(
        self,
        local_analyzer: RuleBasedSeverityAnalyzer | None = None,
        gemini_analyzer: GeminiSeverityAnalyzer | None = None,
        provider: str = "hybrid",
    ) -> None:
        self.local_analyzer = local_analyzer or RuleBasedSeverityAnalyzer()
        self.gemini_analyzer = gemini_analyzer
        self.provider = provider.lower()

    def analyze_severity(self, request: SeverityAnalysisRequest) -> SeverityAnalysisResult:
        # 1. Local-first baseline evaluation
        local_result = self.local_analyzer.analyze_severity(request)

        # If configured for local-only, return Tier 1 immediately
        if self.provider == "local" or not self.gemini_analyzer or not self.gemini_analyzer.is_available():
            return local_result

        # 2. Invoke Gemini Tier if enabled
        try:
            gemini_result = self.gemini_analyzer.analyze_severity(request)

            if gemini_result.status == AIStatus.SUCCESS:
                # Safety Override Check: If Tier 1 identified an unmistakable critical life threat,
                # do not allow external model to downgrade below HIGH/CRITICAL.
                if local_result.is_critical_override and gemini_result.suggested_severity in (
                    IncidentSeverity.LOW,
                    IncidentSeverity.MEDIUM,
                ):
                    logger.warning(
                        "Gemini returned %s but local analyzer flagged critical life hazard. "
                        "Applying critical safeguard override.",
                        gemini_result.suggested_severity.value,
                    )
                    return SeverityAnalysisResult(
                        suggested_severity=local_result.suggested_severity,
                        confidence=local_result.confidence,
                        status=AIStatus.SUCCESS,
                        reasoning=(
                            f"{gemini_result.reasoning} "
                            f"(Safety Override: elevated to {local_result.suggested_severity.value} "
                            "due to confirmed life-safety indicators)."
                        ),
                        risk_factors=list(set(gemini_result.risk_factors + local_result.risk_factors)),
                        analysis_source=SeverityAnalysisSource.LOCAL_RULE_BASED,
                        is_critical_override=True,
                    )

                # Return Gemini result enriched with any unique local risk factors
                combined_factors = list(dict.fromkeys(gemini_result.risk_factors + local_result.risk_factors))
                return SeverityAnalysisResult(
                    suggested_severity=gemini_result.suggested_severity,
                    confidence=gemini_result.confidence,
                    status=AIStatus.SUCCESS,
                    reasoning=gemini_result.reasoning,
                    risk_factors=combined_factors,
                    analysis_source=SeverityAnalysisSource.GEMINI_ONLINE,
                    is_critical_override=gemini_result.is_critical_override or local_result.is_critical_override,
                    raw_score=local_result.raw_score,
                )

            # Gemini returned FALLBACK or UNAVAILABLE
            logger.info("Gemini analysis fell back. Utilizing local-first baseline.")
            return SeverityAnalysisResult(
                suggested_severity=local_result.suggested_severity,
                confidence=local_result.confidence,
                status=AIStatus.FALLBACK,
                reasoning=local_result.reasoning,
                risk_factors=local_result.risk_factors,
                analysis_source=SeverityAnalysisSource.FALLBACK,
                is_critical_override=local_result.is_critical_override,
                raw_score=local_result.raw_score,
                details=f"Fallback from Gemini: {gemini_result.details or gemini_result.reasoning}",
            )

        except Exception as exc:
            logger.warning("Error during hybrid analyzer invocation: %s", exc)
            return SeverityAnalysisResult(
                suggested_severity=local_result.suggested_severity,
                confidence=local_result.confidence,
                status=AIStatus.FALLBACK,
                reasoning=local_result.reasoning,
                risk_factors=local_result.risk_factors,
                analysis_source=SeverityAnalysisSource.FALLBACK,
                is_critical_override=local_result.is_critical_override,
                raw_score=local_result.raw_score,
                details=f"Fallback due to exception: {str(exc)}",
            )


# Global singleton instance cache
_severity_analyzer_instance: BaseSeverityAnalyzer | None = None


def get_severity_analyzer() -> BaseSeverityAnalyzer:
    """Retrieve or construct the configured singleton severity analyzer."""
    global _severity_analyzer_instance
    if _severity_analyzer_instance is None:
        local_eng = RuleBasedSeverityAnalyzer()
        gemini_eng = None

        gemini_key = getattr(settings, "GEMINI_API_KEY", None)
        gemini_model = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")
        timeout_s = getattr(settings, "AI_SEVERITY_TIMEOUT_SECONDS", 2.5)
        provider = getattr(settings, "AI_SEVERITY_PROVIDER", "hybrid")

        if gemini_key:
            gemini_eng = GeminiSeverityAnalyzer(
                api_key=gemini_key,
                model=gemini_model,
                timeout_seconds=timeout_s,
            )

        _severity_analyzer_instance = HybridSeverityAnalyzer(
            local_analyzer=local_eng,
            gemini_analyzer=gemini_eng,
            provider=provider,
        )

    return _severity_analyzer_instance


def set_severity_analyzer(analyzer: BaseSeverityAnalyzer | None) -> None:
    """Override or reset the singleton severity analyzer (useful for testing)."""
    global _severity_analyzer_instance
    _severity_analyzer_instance = analyzer
