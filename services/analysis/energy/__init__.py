"""
GreenCode AI - Energy Consumption and Carbon Emission Estimation Module.
Part of Member 2 (Milestone 3).

Provides:
- EnergyEstimator: Core orchestrator for energy and emissions estimation.
- estimate_from_measurement: Hardware reading adapter.
- estimate_from_model: Empirical power model calculator.
- estimate_carbon: Provenance-backed emission calculator.
- compare_energy, compare_carbon: Comparative savings calculators.
- GRID_INTENSITY_PRESETS, get_grid_intensity_preset: Provenance registry for grid intensities.
"""
from __future__ import annotations

from services.analysis.energy.estimator import (
    GRAMS_PER_KG,
    JOULES_PER_KWH,
    EnergyEstimator,
    compare_carbon,
    compare_energy,
    estimate_carbon,
    estimate_from_measurement,
    estimate_from_model,
)
from services.analysis.energy.registry import (
    GRID_INTENSITY_PRESETS,
    get_grid_intensity_preset,
    list_grid_presets,
)

__all__ = [
    "EnergyEstimator",
    "estimate_from_measurement",
    "estimate_from_model",
    "estimate_carbon",
    "compare_energy",
    "compare_carbon",
    "GRID_INTENSITY_PRESETS",
    "get_grid_intensity_preset",
    "list_grid_presets",
    "JOULES_PER_KWH",
    "GRAMS_PER_KG",
]

