"""Unit tests for the VolunteerDemandEstimator service."""
import pytest

from app.models.enums import IncidentSeverity, IncidentType
from app.services.volunteer_demand_estimator import VolunteerDemandEstimator


def test_benchmark_high_medical_emergency_predicts_five_volunteers():
    """Verify explicit benchmark requirement: HIGH medical emergency requires exactly 5 volunteers."""
    result = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.HIGH,
        incident_type=IncidentType.MEDICAL_EMERGENCY,
        description="Patient in severe respiratory distress, CPR may be needed",
    )
    assert result.estimated_volunteers == 5
    assert result.base_count == 4
    assert result.category_modifier == 1
    assert result.risk_modifier == 0
    assert "Base 4 for HIGH severity" in result.explanation
    assert "+1 for MEDICAL_EMERGENCY category" in result.explanation


def test_low_and_medium_severity_baselines():
    """Verify base quotas for LOW and MEDIUM incidents."""
    res_low = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.LOW,
        incident_type=IncidentType.ROAD_ACCIDENT,
        description="Minor fender bender, no injuries",
    )
    assert res_low.estimated_volunteers == 1
    assert res_low.base_count == 1
    assert res_low.category_modifier == 0

    res_med = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.MEDIUM,
        incident_type=IncidentType.OTHER,
        description="Water pipe burst on main road",
    )
    assert res_med.estimated_volunteers == 2
    assert res_med.base_count == 2


def test_critical_building_collapse_category_modifier():
    """Verify building collapse gives +2 category modifier."""
    result = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.CRITICAL,
        incident_type=IncidentType.BUILDING_COLLAPSE,
        description="Old structure collapsed after tremors",
    )
    # Base 6 + collapse 2 = 8
    assert result.estimated_volunteers == 8
    assert result.base_count == 6
    assert result.category_modifier == 2


def test_anti_ballooning_keyword_deduplication():
    """Verify redundant synonyms within the same risk cluster do not balloon volunteer counts."""
    # Description containing 5 synonyms for entrapment
    description = "People are trapped, pinned down, buried under debris, completely stuck"
    result = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.MEDIUM,
        incident_type=IncidentType.OTHER,
        description=description,
    )
    # Base 2 + ENTRAPMENT 1 = 3 (NOT 2 + 5 = 7!)
    assert result.matched_risk_clusters == ["ENTRAPMENT"]
    assert result.risk_modifier == 1
    assert result.estimated_volunteers == 3


def test_risk_modifier_capped_at_maximum_bonus():
    """Verify total risk modifier bonus is strictly capped at +2 even with multiple clusters."""
    # Description triggering ENTRAPMENT, MASS_CASUALTIES, ACTIVE_HAZARD, SPECIALIZED_RESCUE
    description = (
        "Victims trapped under debris, multiple injured casualties, gas leak explosion imminent, "
        "and water rescue required in deep water"
    )
    result = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.HIGH,
        incident_type=IncidentType.FIRE,
        description=description,
    )
    # Base 4 + Fire 1 = 5.
    # Raw risk clusters = 4 (ENTRAPMENT, MASS_CASUALTIES, ACTIVE_HAZARD, SPECIALIZED_RESCUE), but capped at 2.
    # 5 + 2 = 7
    assert len(result.matched_risk_clusters) == 4
    assert result.risk_modifier == 2
    assert result.estimated_volunteers == 7


def test_hard_cap_enforcement():
    """Verify demand is never allowed to exceed the configured maximum cap."""
    description = "Devastating multi-structure disaster with casualties, fire, explosion, entrapment"
    result = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.CRITICAL,
        incident_type=IncidentType.BUILDING_COLLAPSE,
        description=description,
    )
    # Base 6 + Category 2 + Risk 2 = 10 (Within 10 cap)
    assert result.estimated_volunteers <= 10


def test_hindi_and_hinglish_risk_extraction():
    """Verify Hindi / Hinglish phrases properly map to risk clusters."""
    res_hindi = VolunteerDemandEstimator.estimate_demand(
        severity=IncidentSeverity.HIGH,
        incident_type=IncidentType.ROAD_ACCIDENT,
        description="Gadi palat gayi hai, 2 log andar fase hue hain aur bahut ghayal hain",
    )
    # 'fase' -> ENTRAPMENT, 'bahut ghayal' -> MASS_CASUALTIES
    assert "ENTRAPMENT" in res_hindi.matched_risk_clusters
    assert "MASS_CASUALTIES" in res_hindi.matched_risk_clusters
    assert res_hindi.risk_modifier == 2
    assert res_hindi.estimated_volunteers == 6  # Base 4 + 2 = 6
