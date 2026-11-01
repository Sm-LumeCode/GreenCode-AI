"""
ranking/tiers.py
================
Tier A/B/C classification and tier-ordering utilities (Phase 2, Part B).

Tier definitions (derived from EvidenceTier enum in api/models.py):
  Part 5.4 specification not found in codebase — tier definitions derived
  from EvidenceTier enum in api/models.py.

  Tier A (measured):   runtime_speedup value_kind == "measured" AND verification_passed=True
  Tier B (estimated):  runtime_speedup value_kind == "estimated" AND verification_passed=True
  Tier C (demo_only):  no measured/estimated runtime speedup, but verified

Tier ordering for tie-breaking: A > B > C > none.
"""
from __future__ import annotations

from app.schemas.models import EvidenceTier

# Numeric priority: lower value = higher tier
_TIER_PRIORITY: dict[str, int] = {
    "measured": 0,   # Tier A — highest
    "estimated": 1,  # Tier B
    "demo_only": 2,  # Tier C
    "none": 3,       # Ineligible — lowest
}


def tier_priority(tier: EvidenceTier) -> int:
    """
    Return numeric priority for a tier (lower = better).

    Tier A (measured)  → 0
    Tier B (estimated) → 1
    Tier C (demo_only) → 2
    none               → 3
    """
    return _TIER_PRIORITY.get(str(tier), 3)


def tier_label(tier: EvidenceTier) -> str:
    """Return a human-readable tier label."""
    labels: dict[str, str] = {
        "measured": "Tier A (measured)",
        "estimated": "Tier B (estimated)",
        "demo_only": "Tier C (demo_only)",
        "none": "Ineligible",
    }
    return labels.get(str(tier), f"Unknown ({tier})")


def compare_tiers(tier_a: EvidenceTier, tier_b: EvidenceTier) -> int:
    """
    Compare two tiers.

    Returns:
      -1 if tier_a is higher (better) than tier_b
       0 if equal
      +1 if tier_a is lower (worse) than tier_b
    """
    pa = tier_priority(tier_a)
    pb = tier_priority(tier_b)
    if pa < pb:
        return -1
    if pa > pb:
        return 1
    return 0
