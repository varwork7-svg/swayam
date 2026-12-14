from __future__ import annotations

import logging
import re
import unicodedata
from typing import Set

from app.ai.schemas import AIStatus
from app.ai.severity.base import BaseSeverityAnalyzer
from app.ai.severity.schemas import (
    SeverityAnalysisRequest,
    SeverityAnalysisResult,
    SeverityAnalysisSource,
)
from app.models.enums import IncidentSeverity, IncidentType

logger = logging.getLogger("app.ai.severity.rule_based")

# ---------------------------------------------------------------------------
# Initial Heuristic Baselines by Incident Type (Subject to empirical validation)
# ---------------------------------------------------------------------------
CATEGORY_BASE_SCORES: dict[str, float] = {
    IncidentType.BUILDING_COLLAPSE.value: 55.0,
    IncidentType.FIRE.value: 40.0,
    IncidentType.MEDICAL_EMERGENCY.value: 45.0,
    IncidentType.FLOOD.value: 35.0,
    IncidentType.ROAD_ACCIDENT.value: 35.0,
    IncidentType.CRIME.value: 30.0,
    IncidentType.OTHER.value: 20.0,
}

# ---------------------------------------------------------------------------
# Negation Terms (English, Devanagari Hindi, and Hinglish)
# ---------------------------------------------------------------------------
NEGATION_WORDS: Set[str] = {
    # English
    "no", "not", "none", "neither", "never", "without", "stopped", "zero",
    "clear", "resolved", "fake", "drill", "mock", "false",
    # Hindi (Devanagari)
    "नहीं", "ना", "बिना", "खत्म",
    # Hinglish / Romanized Hindi
    "nahi", "nahin", "nahe", "koi nahi", "kuch nahi", "bina", "khatam",
    "nhi", "na", "mat",
}

# ---------------------------------------------------------------------------
# Hard Critical Hazard Indicators (Non-Cancellable Life Threats)
# Trigger an irrevocable Critical Safeguard Override.
# ---------------------------------------------------------------------------
CRITICAL_HAZARD_PATTERNS: dict[str, list[str]] = {
    "trapped_occupants": [
        "trapped", "stuck inside", "pinned down", "buried under",
        "passengers trapped", "children inside", "people trapped",
        "occupants trapped", "fasa hua", "fanse hue", "daba hua",
        "dabe hue", "फंसे हुए", "दबे हुए", "अंदर फंसे", "फंसे",
    ],
    "severe_casualties": [
        "casualty", "casualties", "fatal", "fatalities", "dead", "unconscious",
        "not breathing", "critical condition", "severe bleeding", "massive blood",
        "behosh", "khoon beh raha", "jaan ka khatra", "maut", "g गंभीर",
        "बेहोश", "खून", "मृत", "मौत", "सांस नहीं", "गंभीर",
    ],
    "explosion_hazard": [
        "explosion", "cylinder blast", "gas leak", "chemical spill",
        "transformer blast", "boiler blast", "dhamaka", "blast",
        "सिलेंडर ब्लास्ट", "धमाका", "विस्फोट", "गैस लीक",
    ],
    "structural_collapse": [
        "building collapsed", "roof collapse", "bridge collapsed",
        "wall collapsed", "structure collapse", "gir gaya", "gir gayi",
        "makan gir", "deewar gir", "पुल गिर", "छत गिर", "मकान गिर",
    ],
    "flash_flood_submersion": [
        "swept away", "submerged car", "water rising fast", "drowning",
        "people washed away", "beh gaye", "doob rahe", "डूबा", "बह गए", "डूब",
    ],
}

# ---------------------------------------------------------------------------
# High Severity Hazard Indicators (+25 to +35 pts)
# ---------------------------------------------------------------------------
HIGH_HAZARD_PATTERNS: dict[str, list[str]] = {
    "heavy_fire_smoke": [
        "huge fire", "heavy smoke", "black smoke", "flames spreading",
        "blaze", "aag lag gayi", "badi aag", "aag fail", "dhuan",
        "आग लग गई", "बड़ी आग", "धुआं",
    ],
    "traffic_highway_pileup": [
        "highway pileup", "multi vehicle", "bus overturned", "truck overturned",
        "head on collision", "gaadi palat gayi", "badi takkar",
        "गाड़ी पलट गई", "टक्कर",
    ],
    "active_danger_infrastructure": [
        "power line down", "electric pole fell", "road blocked",
        "bridge cracked", "taar gir gaya", "bijli ka taar",
        "बिजली का तार", "रास्ता बंद",
    ],
}

# ---------------------------------------------------------------------------
# Medium Severity Hazard Indicators (+10 to +20 pts)
# ---------------------------------------------------------------------------
MEDIUM_HAZARD_PATTERNS: dict[str, list[str]] = {
    "moderate_collision": [
        "collision", "car crashed", "bike accident", "scooter fell",
        "takkar", "chot lagi", "चोट",
    ],
    "localized_waterlogging": [
        "waterlogging", "street flooded", "standing water",
        "paani bhara", "jalbhorav", "पानी भर गया",
    ],
    "localized_smoke": [
        "smoke coming", "small fire", "rubbish fire", "kachra fire",
        "halka dhuan", "हल्का धुआं",
    ],
}

# ---------------------------------------------------------------------------
# Mitigating / Calming Indicators (-20 to -35 pts)
# Strictly ignored if any Critical Hazard indicator is triggered!
# ---------------------------------------------------------------------------
MITIGATING_PATTERNS: dict[str, list[str]] = {
    "hazard_controlled": [
        "under control", "already extinguished", "put out", "contained",
        "firefighters on scene", "fire is out", "situation normal",
        "khatam ho gaya", "bujh gayi", "sab theek", "kaboo me",
        "बुझ गई", "काबू में", "सब ठीक",
    ],
    "minor_scale": [
        "minor damage", "fender bender", "small scratch", "no injuries",
        "nobody hurt", "trash can only", "chhoti moti", "chhota",
        "koi chot nahi", "kisi ko kuch nahi hua", "minor bump",
        "कोई चोट नहीं", "मामूली",
    ],
}


def _tokenize_clause(clause_text: str) -> list[str]:
    """Tokenize text preserving all Unicode letters, marks, and accents (Devanagari matras/halants).

    Replaces punctuation characters (Unicode category 'P') with spaces.
    """
    cleaned = "".join(
        " " if unicodedata.category(c).startswith("P") else c
        for c in clause_text.lower()
    )
    return [token for token in cleaned.split() if token]


def _split_into_clauses(text: str) -> list[str]:
    """Split text into distinct clauses by punctuation and coordinator conjunctions."""
    # Split on punctuation (commas, periods, semicolons, danda, etc.) and clause boundaries (but, par, etc.)
    raw_clauses = re.split(r"[,;:.!?।॥]|\b(?:but|par|lekin|kintu|however)\b", text.lower())
    return [c.strip() for c in raw_clauses if c.strip()]


def _is_pattern_in_clause(pattern: str, tokens: list[str]) -> bool:
    """Check if multi-word or single-word pattern is present in a clause and NOT negated within that clause."""
    pattern_tokens = _tokenize_clause(pattern)
    pat_len = len(pattern_tokens)
    if pat_len == 0 or pat_len > len(tokens):
        return False

    for i in range(len(tokens) - pat_len + 1):
        if tokens[i : i + pat_len] == pattern_tokens:
            # Check preceding negation window within the same clause (up to 3 tokens before)
            pre_window = tokens[max(0, i - 3) : i]
            if any(neg in pre_window for neg in NEGATION_WORDS):
                return False

            # Check trailing negation window within the same clause (e.g. 'fire nahi hai')
            post_window = tokens[i + pat_len : min(len(tokens), i + pat_len + 2)]
            if any(neg in post_window for neg in NEGATION_WORDS):
                return False

            return True

    return False


def _find_pattern_in_text(pattern: str, clauses: list[list[str]]) -> bool:
    """Scan clause by clause so negation in one clause does not leak into another."""
    for clause_tokens in clauses:
        if _is_pattern_in_clause(pattern, clause_tokens):
            return True
    return False


class RuleBasedSeverityAnalyzer(BaseSeverityAnalyzer):
    """Deterministic, safety-aware emergency severity analyzer.

    Features:
    - Zero external dependencies; runs 100% offline with negligible latency.
    - Non-cancellable critical hazard safeguards (mitigating words cannot cancel life danger).
    - Negation and context window parsing in English, Devanagari Hindi, and Hinglish.
    - Contextual visual evidence integration (Phase 5/6 ONNX outputs).
    - Transparent risk factor extraction and diagnostic reasoning.
    """

    def analyze_severity(self, request: SeverityAnalysisRequest) -> SeverityAnalysisResult:
        try:
            # Aggregate textual context
            parts: list[str] = []
            if request.title:
                parts.append(request.title.strip())
            if request.description:
                parts.append(request.description.strip())
            full_text = " ".join(parts).strip()

            # Clause-level tokenization prevents cross-clause negation leakage
            raw_clauses = _split_into_clauses(full_text)
            clause_tokens_list = [_tokenize_clause(c) for c in raw_clauses]

            detected_risk_factors: list[str] = []
            critical_safeguard_triggered = False

            # 1. Base Score from Incident Type
            incident_type_str = ""
            if request.incident_type:
                incident_type_str = (
                    request.incident_type.value
                    if hasattr(request.incident_type, "value")
                    else str(request.incident_type).upper()
                )

            current_score = CATEGORY_BASE_SCORES.get(incident_type_str, 25.0)

            # 2. Check Critical Hazard Patterns (Non-Cancellable Life Threats)
            critical_matches: list[str] = []
            for factor_key, patterns in CRITICAL_HAZARD_PATTERNS.items():
                for pat in patterns:
                    if _find_pattern_in_text(pat, clause_tokens_list):
                        critical_safeguard_triggered = True
                        if factor_key not in detected_risk_factors:
                            detected_risk_factors.append(factor_key)
                        critical_matches.append(pat)
                        break

            if critical_safeguard_triggered:
                # Add heavy critical weight
                current_score += 45.0

            # 3. Check High Hazard Patterns
            for factor_key, patterns in HIGH_HAZARD_PATTERNS.items():
                for pat in patterns:
                    if _find_pattern_in_text(pat, clause_tokens_list):
                        if factor_key not in detected_risk_factors:
                            detected_risk_factors.append(factor_key)
                        current_score += 25.0
                        break

            # 4. Check Medium Hazard Patterns
            for factor_key, patterns in MEDIUM_HAZARD_PATTERNS.items():
                for pat in patterns:
                    if _find_pattern_in_text(pat, clause_tokens_list):
                        if factor_key not in detected_risk_factors:
                            detected_risk_factors.append(factor_key)
                        current_score += 12.0
                        break

            # 5. Visual Context Evidence (Supplementary, not standalone proof)
            if request.image_category and request.image_confidence and request.image_confidence >= 0.70:
                img_cat_lower = request.image_category.lower()
                if "fire" in img_cat_lower:
                    detected_risk_factors.append("visual_fire_detected")
                    current_score += 15.0 * request.image_confidence
                elif "accident" in img_cat_lower:
                    detected_risk_factors.append("visual_accident_detected")
                    current_score += 10.0 * request.image_confidence
                elif "flood" in img_cat_lower:
                    detected_risk_factors.append("visual_flood_detected")
                    current_score += 10.0 * request.image_confidence

            # 6. Mitigating Factors (Strictly bypassed if critical safeguard triggered!)
            mitigating_applied: list[str] = []
            if not critical_safeguard_triggered:
                for factor_key, patterns in MITIGATING_PATTERNS.items():
                    for pat in patterns:
                        if _find_pattern_in_text(pat, clause_tokens_list):
                            mitigating_applied.append(factor_key)
                            current_score -= 25.0
                            break
            else:
                # Log that mitigating words were bypassed due to active critical risk
                for factor_key, patterns in MITIGATING_PATTERNS.items():
                    for pat in patterns:
                        if _find_pattern_in_text(pat, clause_tokens_list):
                            detected_risk_factors.append(f"{factor_key}_suppressed_by_critical_risk")
                            break

            # Clamp score between 5.0 and 100.0
            score = max(5.0, min(100.0, current_score))

            # 7. Map Score to Suggested Severity & Confidence
            # Note: Thresholds are initial heuristics subject to empirical calibration.
            if critical_safeguard_triggered:
                # Critical safeguard guarantees at least HIGH, and CRITICAL if score >= 75
                if score >= 75.0 or len(critical_matches) >= 2:
                    suggested_severity = IncidentSeverity.CRITICAL
                    confidence = 0.90
                else:
                    suggested_severity = IncidentSeverity.HIGH
                    confidence = 0.85
            else:
                if score >= 80.0:
                    suggested_severity = IncidentSeverity.CRITICAL
                    confidence = 0.82
                elif score >= 55.0:
                    suggested_severity = IncidentSeverity.HIGH
                    confidence = 0.80
                elif score >= 32.0:
                    suggested_severity = IncidentSeverity.MEDIUM
                    confidence = 0.78
                else:
                    suggested_severity = IncidentSeverity.LOW
                    confidence = 0.75

            # 8. Generate Diagnostic Rationale
            reason_parts: list[str] = []
            if critical_safeguard_triggered:
                reason_parts.append(
                    f"Immediate life threat identified ({', '.join(critical_matches)}). "
                    "Critical hazard safeguard engaged."
                )
            elif detected_risk_factors:
                clean_factors = [
                    f.replace('_', ' ')
                    for f in detected_risk_factors
                    if not f.endswith("_suppressed_by_critical_risk")
                ]
                reason_parts.append(f"Identified hazard indicators: {', '.join(clean_factors[:3])}.")

            if mitigating_applied:
                reason_parts.append("Mitigating factors reduced operational urgency.")

            if request.image_category and request.image_confidence and request.image_confidence >= 0.70:
                reason_parts.append(
                    f"Corroborated by visual classification: {request.image_category} "
                    f"({int(request.image_confidence * 100)}% confidence)."
                )

            if not reason_parts:
                reason_parts.append(
                    f"Standard assessment based on {incident_type_str or 'general'} incident baseline."
                )

            reasoning = " ".join(reason_parts)

            return SeverityAnalysisResult(
                suggested_severity=suggested_severity,
                confidence=confidence,
                status=AIStatus.SUCCESS,
                reasoning=reasoning,
                risk_factors=detected_risk_factors,
                analysis_source=SeverityAnalysisSource.LOCAL_RULE_BASED,
                is_critical_override=critical_safeguard_triggered,
                raw_score=round(score, 1),
            )

        except Exception as exc:
            logger.error("Unhandled error in RuleBasedSeverityAnalyzer: %s", exc, exc_info=True)
            # Fault-tolerant guarantee: Return safe fallback rather than crashing
            return SeverityAnalysisResult(
                suggested_severity=IncidentSeverity.MEDIUM,
                confidence=0.50,
                status=AIStatus.FALLBACK,
                reasoning="Rule-based analyzer encountered unexpected error. Defaulted to MEDIUM baseline.",
                risk_factors=[],
                analysis_source=SeverityAnalysisSource.FALLBACK,
                is_critical_override=False,
                details=str(exc),
            )
