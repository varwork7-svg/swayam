from __future__ import annotations

import time
import pytest
from unittest.mock import MagicMock, patch

from app.ai.schemas import AIStatus
from app.ai.severity.gemini_analyzer import GeminiSeverityAnalyzer
from app.ai.severity.hybrid import HybridSeverityAnalyzer, get_severity_analyzer, set_severity_analyzer
from app.ai.severity.rule_based import RuleBasedSeverityAnalyzer
from app.ai.severity.schemas import (
    SeverityAnalysisRequest,
    SeverityAnalysisResult,
    SeverityAnalysisSource,
)
from app.models.enums import IncidentSeverity, IncidentType


@pytest.fixture(autouse=True)
def reset_analyzer_singleton():
    """Ensure singleton state is reset before and after each test."""
    set_severity_analyzer(None)
    yield
    set_severity_analyzer(None)


def test_critical_safeguard_not_cancelled_by_mitigating_phrase():
    """Critical hazard safeguard: Mitigating phrases must NOT cancel out life danger."""
    analyzer = RuleBasedSeverityAnalyzer()
    req = SeverityAnalysisRequest(
        title="Fire incident",
        description="The fire is under control, but two people are trapped inside.",
        incident_type=IncidentType.FIRE,
    )
    result = analyzer.analyze_severity(req)

    assert result.status == AIStatus.SUCCESS
    assert result.is_critical_override is True
    # Must be CRITICAL or HIGH, never LOW or MEDIUM
    assert result.suggested_severity in (IncidentSeverity.CRITICAL, IncidentSeverity.HIGH)
    assert any("trapped" in factor for factor in result.risk_factors)
    assert "Critical hazard safeguard engaged" in result.reasoning


def test_negation_handling_english():
    """Context and negation: Negated hazard terms must not trigger hazard points."""
    analyzer = RuleBasedSeverityAnalyzer()

    # Case 1: "no fire"
    req_no_fire = SeverityAnalysisRequest(
        title="Report",
        description="There is no fire now, false alarm, all clear.",
        incident_type=IncidentType.OTHER,
    )
    result_no_fire = analyzer.analyze_severity(req_no_fire)
    assert result_no_fire.suggested_severity == IncidentSeverity.LOW
    assert "visual_fire_detected" not in result_no_fire.risk_factors
    assert result_no_fire.is_critical_override is False

    # Case 2: "no injuries"
    req_no_injuries = SeverityAnalysisRequest(
        title="Minor parking bump",
        description="Two cars bumped in parking lot without injuries, minor damage.",
        incident_type=IncidentType.ROAD_ACCIDENT,
    )
    result_no_injuries = analyzer.analyze_severity(req_no_injuries)
    assert result_no_injuries.suggested_severity == IncidentSeverity.LOW
    assert result_no_injuries.is_critical_override is False


def test_negation_handling_hindi_and_hinglish():
    """Hindi and Hinglish negation: 'koi injured nahi' must not elevate to critical."""
    analyzer = RuleBasedSeverityAnalyzer()

    req = SeverityAnalysisRequest(
        title="Bumper touch",
        description="gaadi thodi takra gayi par koi injured nahi hai, sab theek hai.",
        incident_type=IncidentType.ROAD_ACCIDENT,
    )
    result = analyzer.analyze_severity(req)

    assert result.suggested_severity in (IncidentSeverity.LOW, IncidentSeverity.MEDIUM)
    assert result.is_critical_override is False
    assert "severe_casualties" not in result.risk_factors


def test_multilingual_critical_devanagari_hindi():
    """Devanagari Hindi: Cylinder explosion with trapped victims must trigger CRITICAL."""
    analyzer = RuleBasedSeverityAnalyzer()

    req = SeverityAnalysisRequest(
        title="आपातकालीन कॉल",
        description="सिलेंडर ब्लास्ट हुआ है और दो लोग अंदर फंसे हुए हैं, आग लग गई है।",
        incident_type=IncidentType.FIRE,
    )
    result = analyzer.analyze_severity(req)

    assert result.is_critical_override is True
    assert result.suggested_severity == IncidentSeverity.CRITICAL
    assert any(f in result.risk_factors for f in ["trapped_occupants", "explosion_hazard"])


def test_multilingual_critical_hinglish():
    """Hinglish: Collision with unconscious passenger must trigger CRITICAL."""
    analyzer = RuleBasedSeverityAnalyzer()

    req = SeverityAnalysisRequest(
        title="Accident report",
        description="highway par gaadi palat gayi aur passenger behosh hai, khoon beh raha hai.",
        incident_type=IncidentType.ROAD_ACCIDENT,
    )
    result = analyzer.analyze_severity(req)

    assert result.is_critical_override is True
    assert result.suggested_severity == IncidentSeverity.CRITICAL
    assert "severe_casualties" in result.risk_factors


def test_mitigating_phrases_dampen_benign_incidents():
    """When no critical danger exists, mitigating phrases correctly reduce severity to LOW."""
    analyzer = RuleBasedSeverityAnalyzer()

    req = SeverityAnalysisRequest(
        title="Small leaf burn",
        description="Small rubbish fire on pavement, already extinguished and completely under control.",
        incident_type=IncidentType.FIRE,
    )
    result = analyzer.analyze_severity(req)

    assert result.is_critical_override is False
    assert result.suggested_severity == IncidentSeverity.LOW
    assert "Mitigating factors reduced operational urgency" in result.reasoning


def test_visual_classifier_evidence_incorporation():
    """Image classification is an additional contextual factor, not sole determinant."""
    analyzer = RuleBasedSeverityAnalyzer()

    # Image shows Fire with 94% confidence, but text says small garbage burning under control
    req = SeverityAnalysisRequest(
        title="Pavement fire",
        description="Small trash can fire, already put out with water.",
        incident_type=IncidentType.FIRE,
        image_category="Fire",
        image_confidence=0.94,
    )
    result = analyzer.analyze_severity(req)

    # Visual cue noted, but not escalated to CRITICAL because situation is benign
    assert "visual_fire_detected" in result.risk_factors
    assert result.is_critical_override is False
    assert result.suggested_severity != IncidentSeverity.CRITICAL


def test_hybrid_analyzer_local_only():
    """Hybrid analyzer falls back to Tier 1 when Gemini is disabled or unconfigured."""
    analyzer = HybridSeverityAnalyzer(provider="local")
    req = SeverityAnalysisRequest(
        title="Gas leak",
        description="Strong gas leak detected near residential complex.",
        incident_type=IncidentType.FIRE,
    )
    result = analyzer.analyze_severity(req)

    assert result.status == AIStatus.SUCCESS
    assert result.analysis_source == SeverityAnalysisSource.LOCAL_RULE_BASED
    assert result.suggested_severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL)


def test_hybrid_analyzer_gemini_timeout_fallback():
    """Hybrid analyzer gracefully falls back to Tier 1 on Gemini timeout without raising."""
    mock_gemini = MagicMock(spec=GeminiSeverityAnalyzer)
    mock_gemini.is_available.return_value = True
    # Simulate Gemini failure/fallback
    mock_gemini.analyze_severity.return_value = SeverityAnalysisResult(
        suggested_severity=IncidentSeverity.MEDIUM,
        confidence=0.5,
        status=AIStatus.FALLBACK,
        reasoning="Timeout after 2.5s",
        risk_factors=[],
        analysis_source=SeverityAnalysisSource.FALLBACK,
        details="Timeout after 2.5s",
    )

    analyzer = HybridSeverityAnalyzer(
        gemini_analyzer=mock_gemini,
        provider="hybrid",
    )

    req = SeverityAnalysisRequest(
        title="Severe collapse",
        description="Roof collapsed, people trapped inside.",
        incident_type=IncidentType.BUILDING_COLLAPSE,
    )
    result = analyzer.analyze_severity(req)

    # Must preserve the local safety assessment (CRITICAL due to trapped people)
    assert result.status == AIStatus.FALLBACK
    assert result.suggested_severity == IncidentSeverity.CRITICAL
    assert result.is_critical_override is True
    assert "Fallback from Gemini" in (result.details or "")


def test_fault_tolerant_guarantee_on_empty_request():
    """Total fault-tolerance: empty or malformed inputs never raise unhandled exceptions."""
    analyzer = RuleBasedSeverityAnalyzer()
    req = SeverityAnalysisRequest()
    result = analyzer.analyze_severity(req)

    assert result.status == AIStatus.SUCCESS
    assert result.suggested_severity in (IncidentSeverity.LOW, IncidentSeverity.MEDIUM)
    assert isinstance(result.reasoning, str)
    assert isinstance(result.confidence, float)


def test_rule_based_latency_and_memory_benchmark():
    """Empirical performance test: Measure and record latency percentiles (p50, p95, p99) and peak RAM."""
    import tracemalloc
    import numpy as np

    analyzer = RuleBasedSeverityAnalyzer()
    req = SeverityAnalysisRequest(
        title="Emergency Collision",
        description="Head on collision on Ring Road, passenger trapped inside vehicle with severe bleeding.",
        incident_type=IncidentType.ROAD_ACCIDENT,
        image_category="Road Accident",
        image_confidence=0.91,
    )

    tracemalloc.start()
    latencies_ms: list[float] = []

    # Warmup
    for _ in range(10):
        analyzer.analyze_severity(req)

    # 100 measured iterations
    iterations = 100
    for _ in range(iterations):
        t0 = time.perf_counter()
        analyzer.analyze_severity(req)
        t1 = time.perf_counter()
        latencies_ms.append((t1 - t0) * 1000.0)

    current_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    p50 = float(np.percentile(latencies_ms, 50))
    p95 = float(np.percentile(latencies_ms, 95))
    p99 = float(np.percentile(latencies_ms, 99))
    peak_kb = peak_mem / 1024.0

    print(f"\n[AI Benchmark] RuleBasedSeverityAnalyzer over {iterations} runs:")
    print(f"  Latency: p50={p50:.3f}ms | p95={p95:.3f}ms | p99={p99:.3f}ms")
    print(f"  Peak Memory Allocation: {peak_kb:.2f} KB")

    # Assert reasonable real-world bounds without arbitrary assumptions
    assert p95 < 20.0, f"p95 latency exceeded expected bound: {p95}ms"
    assert peak_kb < 500.0, f"Peak memory allocation exceeded bound: {peak_kb}KB"
