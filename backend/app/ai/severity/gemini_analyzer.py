from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.ai.schemas import AIStatus
from app.ai.severity.base import BaseSeverityAnalyzer
from app.ai.severity.schemas import (
    GeminiSeverityResponseSchema,
    SeverityAnalysisRequest,
    SeverityAnalysisResult,
    SeverityAnalysisSource,
)
from app.models.enums import IncidentSeverity

logger = logging.getLogger("app.ai.severity.gemini")

GEMINI_API_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiSeverityAnalyzer(BaseSeverityAnalyzer):
    """External LLM analyzer utilizing Google Gemini Flash.

    Guarantees:
    - Privacy: Stricts data minimization; never transmits citizen PII or precise coordinates.
    - Safety: Strict HTTP client timeout (default 2.5 seconds).
    - Validation: Enforces strict Pydantic parsing of returned JSON.
    - Fault-tolerance: Handles rate limits, network outages, or malformed LLM outputs safely.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 2.5,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        """Check if Gemini API key is configured."""
        return bool(self.api_key and self.api_key.strip())

    def analyze_severity(self, request: SeverityAnalysisRequest) -> SeverityAnalysisResult:
        if not self.is_available():
            return SeverityAnalysisResult(
                suggested_severity=IncidentSeverity.MEDIUM,
                confidence=0.5,
                status=AIStatus.UNAVAILABLE,
                reasoning="Gemini API key is not configured.",
                risk_factors=[],
                analysis_source=SeverityAnalysisSource.FALLBACK,
                details="GEMINI_API_KEY is not set or empty.",
            )

        # 1. Privacy Data Minimization: Construct sanitized payload without PII or GPS coordinates
        incident_type_str = ""
        if request.incident_type:
            incident_type_str = (
                request.incident_type.value
                if hasattr(request.incident_type, "value")
                else str(request.incident_type)
            )

        sanitized_context = {
            "incident_category": incident_type_str or "UNKNOWN",
            "title": request.title or "",
            "description": request.description or "",
            "visual_classifier_hint": request.image_category or "None",
        }

        system_instruction = (
            "You are an expert emergency dispatch triage AI. Analyze the emergency incident information "
            "and suggest an objective severity level: LOW, MEDIUM, HIGH, or CRITICAL.\n"
            "Criteria:\n"
            "- CRITICAL: Immediate threat to human life, active explosion, structural collapse, or trapped persons.\n"
            "- HIGH: Severe danger, spreading fire, major injuries, road blockage, or flash flooding.\n"
            "- MEDIUM: Moderate emergency requiring localized responder assistance with contained risk.\n"
            "- LOW: Minor incident, resolved hazard, small damage, or negligible safety risk.\n"
            "Return valid JSON only matching the schema: "
            '{"severity": "LOW"|"MEDIUM"|"HIGH"|"CRITICAL", "confidence": float (0.0 to 1.0), "reasoning": "brief string", "risk_factors": ["factor1", "factor2"]}.'
        )

        user_prompt = f"Analyze this emergency report:\n{json.dumps(sanitized_context, ensure_ascii=False)}"

        url = GEMINI_API_ENDPOINT.format(model=self.model)
        headers = {"Content-Type": "application/json"}
        params = {"key": self.api_key}

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [{"text": user_prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
            "systemInstruction": {
                "parts": [{"text": system_instruction}]
            },
        }

        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(url, headers=headers, params=params, json=payload)

            if response.status_code == 429:
                logger.warning("Gemini API rate limit exceeded (HTTP 429).")
                return SeverityAnalysisResult(
                    suggested_severity=IncidentSeverity.MEDIUM,
                    confidence=0.5,
                    status=AIStatus.FALLBACK,
                    reasoning="Gemini rate limit exceeded. Falling back to local analyzer.",
                    risk_factors=[],
                    analysis_source=SeverityAnalysisSource.FALLBACK,
                    details="HTTP 429 Too Many Requests",
                )

            if response.status_code != 200:
                logger.warning("Gemini API returned HTTP %s: %s", response.status_code, response.text)
                return SeverityAnalysisResult(
                    suggested_severity=IncidentSeverity.MEDIUM,
                    confidence=0.5,
                    status=AIStatus.FALLBACK,
                    reasoning="Gemini API request failed. Falling back to local analyzer.",
                    risk_factors=[],
                    analysis_source=SeverityAnalysisSource.FALLBACK,
                    details=f"HTTP {response.status_code}: {response.text[:200]}",
                )

            # Parse Gemini response body
            resp_data = response.json()
            candidates = resp_data.get("candidates", [])
            if not candidates:
                raise ValueError("Gemini returned empty candidates list")

            first_candidate = candidates[0]
            content = first_candidate.get("content", {})
            parts = content.get("parts", [])
            if not parts or "text" not in parts[0]:
                raise ValueError("Gemini returned empty candidate parts")

            raw_text = parts[0]["text"]
            parsed_json = json.loads(raw_text)

            # Strict Pydantic Validation
            validated = GeminiSeverityResponseSchema.model_validate(parsed_json)

            is_critical = validated.severity == IncidentSeverity.CRITICAL

            return SeverityAnalysisResult(
                suggested_severity=validated.severity,
                confidence=round(validated.confidence, 2),
                status=AIStatus.SUCCESS,
                reasoning=validated.reasoning,
                risk_factors=validated.risk_factors,
                analysis_source=SeverityAnalysisSource.GEMINI_ONLINE,
                is_critical_override=is_critical,
            )

        except httpx.TimeoutException as texc:
            logger.warning("Gemini API call timed out after %s seconds: %s", self.timeout_seconds, texc)
            return SeverityAnalysisResult(
                suggested_severity=IncidentSeverity.MEDIUM,
                confidence=0.5,
                status=AIStatus.FALLBACK,
                reasoning="Gemini API request timed out. Falling back to local analyzer.",
                risk_factors=[],
                analysis_source=SeverityAnalysisSource.FALLBACK,
                details=f"Timeout after {self.timeout_seconds}s",
            )
        except Exception as exc:
            logger.warning("Gemini API processing failed: %s", exc)
            return SeverityAnalysisResult(
                suggested_severity=IncidentSeverity.MEDIUM,
                confidence=0.5,
                status=AIStatus.FALLBACK,
                reasoning="Gemini analysis failed. Falling back to local analyzer.",
                risk_factors=[],
                analysis_source=SeverityAnalysisSource.FALLBACK,
                details=str(exc),
            )
