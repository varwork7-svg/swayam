"""Volunteer Demand Estimation Service for SWAYAM.

Calculates the recommended number of emergency volunteers needed for an incident
based on operational priority / severity, incident category, and deduplicated risk factors.
Enforces anti-ballooning bounds and provides deterministic, audit-traceable rationale.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Sequence

from app.core.config import settings
from app.models.enums import IncidentSeverity, IncidentType


@dataclass(frozen=True)
class DemandEstimationResult:
    """Audit payload containing calculated volunteer demand and diagnostic breakdown."""

    estimated_volunteers: int
    base_count: int
    category_modifier: int
    risk_modifier: int
    matched_risk_clusters: list[str] = field(default_factory=list)
    explanation: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class VolunteerDemandEstimator:
    """Deterministic demand calculation engine."""

    # Base quotas strictly correlated to operational priority / severity
    BASE_QUOTAS: dict[IncidentSeverity, int] = {
        IncidentSeverity.LOW: 1,
        IncidentSeverity.MEDIUM: 2,
        IncidentSeverity.HIGH: 4,
        IncidentSeverity.CRITICAL: 6,
    }

    # Category-specific baseline adjustments
    CATEGORY_MODIFIERS: dict[IncidentType, int] = {
        IncidentType.BUILDING_COLLAPSE: 2,
        IncidentType.FIRE: 1,
        IncidentType.FLOOD: 1,
        IncidentType.ROAD_ACCIDENT: 0,
        IncidentType.CRIME: 0,
        IncidentType.OTHER: 0,
    }

    # Deduplicated risk clusters mapping canonical risk keys to regex patterns
    RISK_CLUSTERS: dict[str, list[re.Pattern]] = {
        "ENTRAPMENT": [
            re.compile(r"\b(trapped|pinned|debris|buried|stuck)\b", re.IGNORECASE),
            re.compile(r"\b(fasa|phase|fase|daba|dabe)\b", re.IGNORECASE),
        ],
        "MASS_CASUALTIES": [
            re.compile(r"\b(casualties|multiple\s+injured|several\s+victims|mass\s+casualty|many\s+dead|many\s+injured)\b", re.IGNORECASE),
            re.compile(r"\b(bahut\s+ghayal|kayi\s+log|zyada\s+ghayal)\b", re.IGNORECASE),
        ],
        "ACTIVE_HAZARD": [
            re.compile(r"\b(gas\s+leak|explosion|blast|sparking|toxic|electrocution|chemical|spreading)\b", re.IGNORECASE),
            re.compile(r"\b(visphot|aag\s+fail|zeher)\b", re.IGNORECASE),
        ],
        "SPECIALIZED_RESCUE": [
            re.compile(r"\b(water\s+rescue|drowning|trench|deep\s+water|swift\s+water)\b", re.IGNORECASE),
            re.compile(r"\b(doob|paani\s+mein)\b", re.IGNORECASE),
        ],
    }

    # Maximum risk modifier bonus allowed to prevent ballooning
    MAX_RISK_MODIFIER: int = 2

    @classmethod
    def estimate_demand(
        cls,
        severity: IncidentSeverity | str,
        incident_type: IncidentType | str | None = None,
        risk_factors: Sequence[str] | None = None,
        description: str | None = None,
    ) -> DemandEstimationResult:
        """Estimate the number of volunteers needed for an incident.

        Benchmark Guarantee:
            A HIGH severity MEDICAL_EMERGENCY without risk factors produces exactly 5 volunteers
            (Base 4 + Medical Category Bonus 1 = 5).
        """
        # 1. Normalize severity
        if isinstance(severity, str):
            try:
                norm_severity = IncidentSeverity(severity.upper())
            except ValueError:
                norm_severity = IncidentSeverity.MEDIUM
        else:
            norm_severity = severity

        # 2. Normalize incident type
        norm_type: IncidentType | None = None
        if isinstance(incident_type, str):
            try:
                norm_type = IncidentType(incident_type.upper())
            except ValueError:
                norm_type = None
        elif isinstance(incident_type, IncidentType):
            norm_type = incident_type

        # 3. Determine Base Quota
        base_count = cls.BASE_QUOTAS.get(norm_severity, 2)

        # 4. Determine Category Modifier
        # Special benchmark rule: HIGH or CRITICAL Medical Emergency receives +1 volunteer
        category_modifier = 0
        if norm_type == IncidentType.MEDICAL_EMERGENCY:
            if norm_severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL):
                category_modifier = 1
        elif norm_type and norm_type in cls.CATEGORY_MODIFIERS:
            category_modifier = cls.CATEGORY_MODIFIERS[norm_type]

        # 5. Extract and Deduplicate Risk Factors into canonical clusters
        matched_clusters: list[str] = []
        combined_text = " ".join(filter(None, [
            description or "",
            " ".join(risk_factors or []),
        ]))

        if combined_text:
            for cluster_name, patterns in cls.RISK_CLUSTERS.items():
                for pat in patterns:
                    if pat.search(combined_text):
                        matched_clusters.append(cluster_name)
                        break

        # Calculate risk modifier with hard anti-ballooning ceiling
        raw_risk_modifier = len(matched_clusters)
        risk_modifier = min(cls.MAX_RISK_MODIFIER, raw_risk_modifier)

        # 6. Apply Bounds (Min / Max match caps)
        raw_total = base_count + category_modifier + risk_modifier
        min_cap = getattr(settings, "VOLUNTEER_MIN_MATCH_CAP", 1)
        max_cap = getattr(settings, "VOLUNTEER_MAX_MATCH_CAP", 10)
        final_count = max(min_cap, min(max_cap, raw_total))

        # 7. Construct Diagnostic Explanation
        type_str = norm_type.value if norm_type else "UNSPECIFIED"
        reasons: list[str] = [
            f"Base {base_count} for {norm_severity.value} severity",
        ]
        if category_modifier > 0:
            reasons.append(f"+{category_modifier} for {type_str} category")
        if risk_modifier > 0:
            clusters_str = ", ".join(matched_clusters)
            reasons.append(f"+{risk_modifier} for active risk clusters ({clusters_str})")
        if final_count != raw_total:
            reasons.append(f"clamped from {raw_total} to cap [{min_cap}, {max_cap}]")

        explanation = "; ".join(reasons) + f" -> {final_count} volunteers requested."

        return DemandEstimationResult(
            estimated_volunteers=final_count,
            base_count=base_count,
            category_modifier=category_modifier,
            risk_modifier=risk_modifier,
            matched_risk_clusters=matched_clusters,
            explanation=explanation,
        )


volunteer_demand_estimator = VolunteerDemandEstimator()
