"""
Unit and integration tests for Member 2 Milestone 3:
Energy Consumption and Carbon Emission Estimation.

Tests:
1. Measured energy input (direct hardware readings, Joules to kWh conversion).
2. Model-based energy estimation (CPU TDP, idle power, memory power, duration).
3. Missing CPU or memory measurements (defensible 'unavailable' handling, no invented numbers).
4. Missing power configuration (returns 'unavailable').
5. Missing grid carbon intensity (returns 'unavailable').
6. Carbon calculation and unit conversions (Joules <-> kWh, gCO2e <-> kgCO2e).
7. Original-versus-optimized energy and carbon comparison (savings, percentages, summaries).
8. Invalid or incomplete provenance (empty source, region, period, negative intensity).
9. Zero and unusually large input values (zero duration, zero energy, mega-scale values).
10. Unavailable measurement handling (syntax error, runtime error, timeout).
11. CLI benchmark energy and carbon integration (flags, presets, provenance enforcement).
"""
import json
from typing import Literal
import pytest
from pydantic import ValidationError

from services.analysis.energy import (
    GRAMS_PER_KG,
    JOULES_PER_KWH,
    EnergyEstimator,
    compare_carbon,
    compare_energy,
    estimate_carbon,
    estimate_from_measurement,
    estimate_from_model,
    get_grid_intensity_preset,
    list_grid_presets,
)
from services.analysis.energy.registry import GRID_INTENSITY_PRESETS
from services.analysis.schemas import (
    BenchmarkComparison,
    BenchmarkRunResult,
    CarbonEmission,
    CarbonIntensityConfig,
    CarbonIntensityProvenance,
    EnergyConsumption,
    ExecutionTimingStats,
    PowerModelConfig,
    ResourceUsageStats,
)
from services.analysis.tests.test_cli import run_cli


# ─────────────────────────────────────────────────────────────
#  Helpers & Fixtures
# ─────────────────────────────────────────────────────────────

def make_timing_stats(median_ms: float = 100.0) -> ExecutionTimingStats:
    return ExecutionTimingStats(
        mean_ms=median_ms,
        median_ms=median_ms,
        min_ms=median_ms * 0.9,
        max_ms=median_ms * 1.1,
        std_dev_ms=0.01,
        iterations=5,
        raw_times_ms=[median_ms] * 5,
    )


def make_resource_stats(cpu_pct: float = 50.0, peak_mem_mb: float = 1024.0) -> ResourceUsageStats:
    return ResourceUsageStats(
        peak_memory_mb=peak_mem_mb,
        memory_status="measured",
        cpu_percent=cpu_pct,
        cpu_status="measured",
    )


def make_provenance(metric: Literal["CO2e", "CO2"] = "CO2e") -> CarbonIntensityProvenance:
    return CarbonIntensityProvenance(
        source="EPA eGRID 2022 (released Jan 2024)",
        region="CAMX (WECC California)",
        applicable_period="2022",
        metric=metric,
        description="California subregion emission factor",
    )


def make_carbon_intensity_config(intensity: float = 200.0) -> CarbonIntensityConfig:
    return CarbonIntensityConfig(
        intensity_g_per_kwh=intensity,
        provenance=make_provenance(),
    )


# ─────────────────────────────────────────────────────────────
#  1. Measured Energy Input
# ─────────────────────────────────────────────────────────────

def test_measured_energy_input():
    """Verifies direct hardware energy readings and proper status/unit conversions."""
    # 3,600,000 Joules = exactly 1.0 kWh
    result = estimate_from_measurement(measured_joules=3_600_000.0, duration_seconds=10.0)

    assert result.status == "measured"
    assert result.method == "measured"
    assert result.joules == 3_600_000.0
    assert result.kwh == 1.0
    assert result.duration_seconds == 10.0
    assert "Direct hardware" in (result.explanation or "")

    # Arbitrary value: 720 Joules
    res_small = estimate_from_measurement(measured_joules=720.0, duration_seconds=0.5)
    assert res_small.status == "measured"
    assert res_small.joules == 720.0
    assert res_small.kwh == pytest.approx(720.0 / JOULES_PER_KWH)


def test_measured_energy_negative_input():
    """Negative measured energy must return unavailable rather than corrupting metrics."""
    result = estimate_from_measurement(measured_joules=-50.0)
    assert result.status == "unavailable"
    assert result.method == "unavailable"
    assert result.joules is None
    assert result.kwh is None


# ─────────────────────────────────────────────────────────────
#  2. Model-Based Energy Estimation
# ─────────────────────────────────────────────────────────────

def test_model_based_energy_estimation():
    """
    Verifies model-based energy calculation with CPU TDP, idle power, RAM power, and duration.
    
    Formula test:
      T = 100 ms = 0.1 s
      cpu_tdp = 65.0W, cpu_idle = 15.0W, cpu_percent = 50.0%
      P_cpu = 15 + (65 - 15) * 0.50 = 40.0 W
      E_cpu = 40.0 W * 0.1 s = 4.0 Joules

      RAM: 1024 MB = 1 GB, ram_power_factor = 0.4 W/GB
      P_ram = 1 * 0.4 = 0.4 W
      E_ram = 0.4 W * 0.1 s = 0.04 Joules

      E_total = 4.04 Joules
      kWh = 4.04 / 3,600,000 = 1.1222e-6 kWh
    """
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=100.0),
        resources=make_resource_stats(cpu_pct=50.0, peak_mem_mb=1024.0),
        iterations_requested=5,
        iterations_completed=5,
    )

    power_model = PowerModelConfig(
        cpu_tdp_watts=65.0,
        cpu_idle_watts=15.0,
        memory_power_watts_per_gb=0.4,
    )

    energy = estimate_from_model(bench_result, power_model)

    assert energy.status == "estimated"
    assert energy.method == "model_based"
    assert energy.joules == pytest.approx(4.04, abs=1e-5)
    assert energy.kwh == pytest.approx(4.04 / JOULES_PER_KWH, abs=1e-10)
    assert energy.cpu_joules == pytest.approx(4.0, abs=1e-5)
    assert energy.memory_joules == pytest.approx(0.04, abs=1e-5)
    assert energy.duration_seconds == pytest.approx(0.1, abs=1e-5)
    assert "Model-based estimate" in (energy.explanation or "")


def test_model_based_energy_without_memory_factor():
    """Verifies that model works purely with CPU when memory factor is not specified."""
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=200.0),
        resources=make_resource_stats(cpu_pct=100.0, peak_mem_mb=512.0),
        iterations_requested=5,
        iterations_completed=5,
    )

    power_model = PowerModelConfig(
        cpu_tdp_watts=50.0,
        cpu_idle_watts=10.0,
        memory_power_watts_per_gb=None,  # No RAM power factor configured
    )

    energy = estimate_from_model(bench_result, power_model)

    # 100% CPU: P_cpu = 10 + 40 * 1.0 = 50.0 W. T = 0.2 s -> E = 10.0 Joules.
    assert energy.status == "estimated"
    assert energy.joules == pytest.approx(10.0, abs=1e-4)
    assert energy.cpu_joules == pytest.approx(10.0, abs=1e-4)
    assert energy.memory_joules is None


def test_cpu_utilization_multicore_clamping_100_200_400():
    """
    Verifies that multi-core CPU utilization (100%, 200%, 400%) is properly clamped
    to 100% load so calculated CPU power strictly cannot exceed configured max power (cpu_tdp_watts).
    """
    power_model = PowerModelConfig(cpu_tdp_watts=65.0, cpu_idle_watts=15.0)
    duration_s = 0.5  # 500 ms

    for util in [100.0, 200.0, 400.0]:
        bench_result = BenchmarkRunResult(
            status="success",
            timing=make_timing_stats(median_ms=500.0),
            resources=make_resource_stats(cpu_pct=util),
            iterations_requested=5,
            iterations_completed=5,
        )
        energy = estimate_from_model(bench_result, power_model, duration_seconds=duration_s)

        assert energy.status == "estimated"
        # At 100%, 200%, 400%: Power must equal exactly 65.0W (TDP), never exceeding it
        assert energy.cpu_joules == pytest.approx(65.0 * duration_s, abs=1e-5)
        assert energy.joules == pytest.approx(65.0 * duration_s, abs=1e-5)
        assert energy.joules is not None
        # Power strictly <= cpu_tdp_watts
        assert energy.joules <= power_model.cpu_tdp_watts * duration_s

        if util > 100.0:
            assert "clamped to 100.0%" in (energy.explanation or "")


# ─────────────────────────────────────────────────────────────
#  3. Missing CPU or Memory Measurements (Defensibility)
# ─────────────────────────────────────────────────────────────

def test_missing_cpu_measurement_returns_unavailable():
    """
    Defensibility Rule: If CPU utilization could not be measured, the engine
    must strictly return 'unavailable' rather than fabricating a default CPU percent.
    """
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=100.0),
        resources=ResourceUsageStats(
            peak_memory_mb=500.0,
            memory_status="measured",
            cpu_percent=None,            # CPU unavailable!
            cpu_status="unavailable",
        ),
        iterations_requested=5,
        iterations_completed=5,
    )

    power_model = PowerModelConfig(cpu_tdp_watts=65.0)
    energy = estimate_from_model(bench_result, power_model)

    assert energy.status == "unavailable"
    assert energy.method == "unavailable"
    assert energy.joules is None
    assert energy.kwh is None
    assert "CPU utilization measurement is unavailable" in (energy.explanation or "")


def test_missing_memory_measurement_when_ram_modeled():
    """
    If power model explicitly specifies memory power factor, but memory measurement
    was unavailable, energy must be reported as unavailable rather than inventing memory usage.
    """
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=100.0),
        resources=ResourceUsageStats(
            peak_memory_mb=None,         # Memory unavailable!
            memory_status="unavailable",
            cpu_percent=40.0,
            cpu_status="measured",
        ),
        iterations_requested=5,
        iterations_completed=5,
    )

    power_model = PowerModelConfig(
        cpu_tdp_watts=65.0,
        memory_power_watts_per_gb=0.3725,  # Requires memory!
    )
    energy = estimate_from_model(bench_result, power_model)

    assert energy.status == "unavailable"
    assert energy.joules is None
    assert "Memory measurement is unavailable" in (energy.explanation or "")


# ─────────────────────────────────────────────────────────────
#  4. Missing Power Configuration
# ─────────────────────────────────────────────────────────────

def test_missing_power_configuration_returns_unavailable():
    """If no power model is configured, estimation returns unavailable."""
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=50.0),
        resources=make_resource_stats(),
        iterations_requested=5,
        iterations_completed=5,
    )

    energy = estimate_from_model(bench_result, power_model=None)
    assert energy.status == "unavailable"
    assert energy.joules is None
    assert "No power model configuration provided" in (energy.explanation or "")


def test_invalid_power_model_idle_exceeds_tdp():
    """Power model where idle power > TDP must fail validation or return unavailable."""
    # Schema validation check
    with pytest.raises(Exception):
        PowerModelConfig(cpu_tdp_watts=30.0, cpu_idle_watts=50.0).validate_power_levels()


# ─────────────────────────────────────────────────────────────
#  5. Missing Grid Carbon Intensity
# ─────────────────────────────────────────────────────────────

def test_missing_grid_carbon_intensity_returns_unavailable():
    """Without grid carbon intensity, carbon emissions must be reported as unavailable."""
    energy = EnergyConsumption(
        status="measured",
        method="measured",
        joules=1000.0,
        kwh=1000.0 / JOULES_PER_KWH,
    )

    carbon = estimate_carbon(energy, grid_intensity=None)
    assert carbon.status == "unavailable"
    assert carbon.g_co2e is None
    assert carbon.kg_co2e is None
    assert "Grid carbon intensity configuration is missing" in (carbon.explanation or "")


def test_carbon_when_energy_is_unavailable():
    """If energy is unavailable, carbon emissions must also report unavailable."""
    energy_unavail = EnergyConsumption(status="unavailable", method="unavailable")
    grid = make_carbon_intensity_config(intensity=300.0)

    carbon = estimate_carbon(energy_unavail, grid_intensity=grid)
    assert carbon.status == "unavailable"
    assert carbon.g_co2e is None


# ─────────────────────────────────────────────────────────────
#  6. Carbon Calculation and Unit Conversions
# ─────────────────────────────────────────────────────────────

def test_carbon_calculation_and_unit_conversions():
    """
    Verifies mathematical accuracy of emissions calculation:
      Energy: 7,200,000 Joules = 2.0 kWh
      Grid Intensity: 300.0 gCO2e/kWh
      Emissions: 2.0 kWh * 300.0 gCO2e/kWh = 600.0 gCO2e = 0.6 kgCO2e
    """
    energy = EnergyConsumption(
        status="estimated",
        method="model_based",
        joules=7_200_000.0,
        kwh=2.0,
        duration_seconds=10.0,
    )

    grid = make_carbon_intensity_config(intensity=300.0)
    carbon = estimate_carbon(energy, grid_intensity=grid)

    assert carbon.status == "estimated"
    assert carbon.g_co2e == pytest.approx(600.0, abs=1e-5)
    assert carbon.kg_co2e == pytest.approx(0.6, abs=1e-8)
    assert carbon.grid_intensity is not None
    assert carbon.grid_intensity.intensity_g_per_kwh == 300.0


# ─────────────────────────────────────────────────────────────
#  7. Original-versus-Optimized Energy & Carbon Comparison
# ─────────────────────────────────────────────────────────────

def test_energy_and_carbon_comparison_savings():
    """Verifies savings calculations when optimization reduces runtime and energy."""
    # Original: 100 Joules, 100 gCO2e
    orig_energy = EnergyConsumption(
        status="estimated",
        method="model_based",
        joules=100.0,
        kwh=100.0 / JOULES_PER_KWH,
    )
    grid = make_carbon_intensity_config(intensity=225.62)
    orig_carbon = CarbonEmission(
        status="estimated",
        g_co2e=0.05,
        kg_co2e=0.00005,
        grid_intensity=grid,
    )

    # Optimized: 25 Joules (75% savings), 0.0125 gCO2e
    opt_energy = EnergyConsumption(
        status="estimated",
        method="model_based",
        joules=25.0,
        kwh=25.0 / JOULES_PER_KWH,
    )
    opt_carbon = CarbonEmission(
        status="estimated",
        g_co2e=0.0125,
        kg_co2e=0.0000125,
        grid_intensity=grid,
    )

    energy_comp = compare_energy(orig_energy, opt_energy)
    assert energy_comp.is_valid_comparison is True
    assert energy_comp.energy_savings_joules == pytest.approx(75.0, abs=1e-6)
    assert energy_comp.energy_savings_percent == pytest.approx(75.0, abs=0.1)
    assert "Energy reduced by +75.0%" in energy_comp.comparison_summary

    carbon_comp = compare_carbon(orig_carbon, opt_carbon)
    assert carbon_comp.is_valid_comparison is True
    assert carbon_comp.carbon_savings_gco2e == pytest.approx(0.0375, abs=1e-6)
    assert carbon_comp.carbon_savings_percent == pytest.approx(75.0, abs=0.1)
    assert "Carbon emissions reduced by +75.0%" in carbon_comp.comparison_summary


def test_energy_comparison_mixed_methods_invalid():
    """
    Verifies that comparing a measured candidate against a model-based candidate
    is marked invalid (is_valid_comparison=False) with a clear explanation.
    """
    measured_cand = EnergyConsumption(
        status="measured",
        method="measured",
        joules=10.0,
        kwh=10.0 / JOULES_PER_KWH,
    )
    model_cand = EnergyConsumption(
        status="estimated",
        method="model_based",
        joules=8.0,
        kwh=8.0 / JOULES_PER_KWH,
    )

    # measured vs model_based
    comp1 = compare_energy(measured_cand, model_cand)
    assert comp1.is_valid_comparison is False
    assert comp1.energy_savings_joules is None
    assert "incompatible evaluation methods" in comp1.comparison_summary

    # model_based vs measured
    comp2 = compare_energy(model_cand, measured_cand)
    assert comp2.is_valid_comparison is False
    assert comp2.energy_savings_joules is None
    assert "incompatible evaluation methods" in comp2.comparison_summary


def test_carbon_comparison_mismatched_factors_and_provenance_invalid():
    """
    Verifies that carbon comparisons with mismatched grid intensity factors,
    different regions, different periods, or different metrics are marked invalid.
    """
    # Candidate 1: 300 gCO2e/kWh in CAMX
    grid1 = CarbonIntensityConfig(
        intensity_g_per_kwh=300.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2e",
        ),
    )
    c1 = CarbonEmission(status="estimated", metric="CO2e", g_co2e=3.0, kg_co2e=0.003, grid_intensity=grid1)

    # Candidate 2: 400 gCO2e/kWh (different factor!)
    grid2 = CarbonIntensityConfig(
        intensity_g_per_kwh=400.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2e",
        ),
    )
    c2 = CarbonEmission(status="estimated", metric="CO2e", g_co2e=2.0, kg_co2e=0.002, grid_intensity=grid2)

    comp_factor_mismatch = compare_carbon(c1, c2)
    assert comp_factor_mismatch.is_valid_comparison is False
    assert comp_factor_mismatch.carbon_savings_gco2e is None
    assert "factor mismatch" in comp_factor_mismatch.comparison_summary

    # Candidate 3: Same factor (300.0) but different region!
    grid3 = CarbonIntensityConfig(
        intensity_g_per_kwh=300.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="ERCT (ERCOT Texas)",
            applicable_period="2022",
            metric="CO2e",
        ),
    )
    c3 = CarbonEmission(status="estimated", metric="CO2e", g_co2e=2.0, kg_co2e=0.002, grid_intensity=grid3)

    comp_region_mismatch = compare_carbon(c1, c3)
    assert comp_region_mismatch.is_valid_comparison is False
    assert "region" in comp_region_mismatch.comparison_summary

    # Candidate 4: Same factor (300.0) but different metric (CO2 vs CO2e)!
    grid4 = CarbonIntensityConfig(
        intensity_g_per_kwh=300.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2",  # CO2 only!
        ),
    )
    c4 = CarbonEmission(status="estimated", metric="CO2", g_co2e=2.0, kg_co2e=0.002, grid_intensity=grid4)

    comp_metric_mismatch = compare_carbon(c1, c4)
    assert comp_metric_mismatch.is_valid_comparison is False
    assert "metric" in comp_metric_mismatch.comparison_summary


def test_carbon_comparison_internal_metric_mismatch_with_own_provenance():
    """
    Verifies that compare_carbon rejects comparisons where either candidate's
    emission metric does not match its own grid provenance metric (both CO2 and CO2e cases).
    """
    grid_co2e = CarbonIntensityConfig(
        intensity_g_per_kwh=300.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2e",
        ),
    )
    grid_co2 = CarbonIntensityConfig(
        intensity_g_per_kwh=300.0,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2",
        ),
    )

    valid_co2e = CarbonEmission(status="estimated", metric="CO2e", g_co2e=2.0, kg_co2e=0.002, grid_intensity=grid_co2e)
    valid_co2 = CarbonEmission(status="estimated", metric="CO2", g_co2e=2.0, kg_co2e=0.002, grid_intensity=grid_co2)

    # Case 1: Original has metric="CO2" but its provenance is "CO2e"
    orig_mismatch_co2_vs_co2e = CarbonEmission(
        status="estimated",
        metric="CO2",  # Mismatched with grid_co2e
        g_co2e=3.0,
        kg_co2e=0.003,
        grid_intensity=grid_co2e,
    )
    comp1 = compare_carbon(orig_mismatch_co2_vs_co2e, valid_co2e)
    assert comp1.is_valid_comparison is False
    assert comp1.carbon_savings_gco2e is None
    assert comp1.carbon_savings_kgco2e is None
    assert comp1.carbon_savings_percent is None
    assert "candidate emission metric does not match its own grid provenance metric" in comp1.comparison_summary
    assert "original candidate emission metric 'CO2' does not match its grid provenance metric 'CO2e'" in comp1.comparison_summary

    # Case 2: Original has metric="CO2e" but its provenance is "CO2"
    orig_mismatch_co2e_vs_co2 = CarbonEmission(
        status="estimated",
        metric="CO2e",  # Mismatched with grid_co2
        g_co2e=3.0,
        kg_co2e=0.003,
        grid_intensity=grid_co2)
    comp2 = compare_carbon(orig_mismatch_co2e_vs_co2, valid_co2)
    assert comp2.is_valid_comparison is False
    assert comp2.carbon_savings_gco2e is None
    assert "original candidate emission metric 'CO2e' does not match its grid provenance metric 'CO2'" in comp2.comparison_summary

    # Case 3: Optimized has metric="CO2" but its provenance is "CO2e"
    opt_mismatch_co2_vs_co2e = CarbonEmission(
        status="estimated",
        metric="CO2",  # Mismatched with grid_co2e
        g_co2e=1.5,
        kg_co2e=0.0015,
        grid_intensity=grid_co2e,
    )
    comp3 = compare_carbon(valid_co2e, opt_mismatch_co2_vs_co2e)
    assert comp3.is_valid_comparison is False
    assert comp3.carbon_savings_gco2e is None
    assert "optimized candidate emission metric 'CO2' does not match its grid provenance metric 'CO2e'" in comp3.comparison_summary

    # Case 4: Optimized has metric="CO2e" but its provenance is "CO2"
    opt_mismatch_co2e_vs_co2 = CarbonEmission(
        status="estimated",
        metric="CO2e",  # Mismatched with grid_co2
        g_co2e=1.5,
        kg_co2e=0.0015,
        grid_intensity=grid_co2,
    )
    comp4 = compare_carbon(valid_co2, opt_mismatch_co2e_vs_co2)
    assert comp4.is_valid_comparison is False
    assert comp4.carbon_savings_gco2e is None
    assert "optimized candidate emission metric 'CO2e' does not match its grid provenance metric 'CO2'" in comp4.comparison_summary

    # Case 5: Both candidates have internal mismatches
    comp5 = compare_carbon(orig_mismatch_co2_vs_co2e, opt_mismatch_co2e_vs_co2)
    assert comp5.is_valid_comparison is False
    assert comp5.carbon_savings_gco2e is None
    assert "original candidate emission metric 'CO2' does not match its grid provenance metric 'CO2e'" in comp5.comparison_summary
    assert "optimized candidate emission metric 'CO2e' does not match its grid provenance metric 'CO2'" in comp5.comparison_summary


def test_energy_comparison_invalid_when_one_candidate_unavailable():
    """Comparison must be marked invalid if one candidate lacks valid energy."""
    orig_energy = EnergyConsumption(status="measured", method="measured", joules=50.0, kwh=50.0 / JOULES_PER_KWH)
    opt_energy = EnergyConsumption(status="unavailable", method="unavailable")

    comp = compare_energy(orig_energy, opt_energy)
    assert comp.is_valid_comparison is False
    assert comp.energy_savings_joules is None
    assert comp.energy_savings_percent is None
    assert "optimized energy unavailable" in comp.comparison_summary


# ─────────────────────────────────────────────────────────────
#  8. Invalid or Incomplete Provenance
# ─────────────────────────────────────────────────────────────

def test_incomplete_provenance_rejected():
    """Provenance missing source, region, or date period must be rejected."""
    # Missing source
    with pytest.raises(ValidationError):
        CarbonIntensityProvenance(source="", region="US", applicable_period="2022")

    # Missing region
    with pytest.raises(ValidationError):
        CarbonIntensityProvenance(source="IEA", region="", applicable_period="2022")

    # Missing applicable_period
    with pytest.raises(ValidationError):
        CarbonIntensityProvenance(source="IEA", region="US", applicable_period="")


def test_non_positive_carbon_intensity_rejected():
    """Zero or negative carbon intensity must be rejected by schema."""
    with pytest.raises(ValidationError):
        CarbonIntensityConfig(intensity_g_per_kwh=0.0, provenance=make_provenance())

    with pytest.raises(ValidationError):
        CarbonIntensityConfig(intensity_g_per_kwh=-150.0, provenance=make_provenance())


def test_provenance_presets_registry():
    """Verifies that all registry presets have full provenance metadata and valid metric."""
    presets = list_grid_presets()
    assert len(presets) >= 5
    for key in presets:
        config = get_grid_intensity_preset(key)
        assert config is not None
        assert config.intensity_g_per_kwh > 0.0
        assert len(config.provenance.source.strip()) > 0
        assert len(config.provenance.region.strip()) > 0
        assert len(config.provenance.applicable_period.strip()) > 0
        assert config.provenance.metric in ("CO2", "CO2e")


def test_carbon_provenance_co2_vs_co2e_metric():
    """
    Verifies that the registry explicitly distinguishes between CO2-only factors
    (e.g. US eGRID, California CAMX, Germany UBA, India CEA) and CO2e factors (e.g. FR RTE, UK DESNZ).
    """
    # Global IEA was removed due to uncertain primary grid accounting methodology
    assert get_grid_intensity_preset("GLOBAL") is None

    # US eGRID 2022 is CO2-only
    us_preset = get_grid_intensity_preset("US")
    assert us_preset is not None
    assert us_preset.provenance.metric == "CO2"
    assert us_preset.intensity_g_per_kwh == 373.35
    assert us_preset.provenance.description is not None
    assert "excludes transmission and distribution" in us_preset.provenance.description

    # California CAMX eGRID 2022 is CO2-only
    ca_preset = get_grid_intensity_preset("US-CA")
    assert ca_preset is not None
    assert ca_preset.provenance.metric == "CO2"
    assert ca_preset.intensity_g_per_kwh == 225.62
    assert ca_preset.provenance.description is not None
    assert "excludes transmission and distribution" in ca_preset.provenance.description

    # France RTE 2023 is CO2e direct generation
    fr_preset = get_grid_intensity_preset("FR")
    assert fr_preset is not None
    assert fr_preset.provenance.metric == "CO2e"
    assert fr_preset.intensity_g_per_kwh == 32.4
    assert fr_preset.provenance.applicable_period == "2023"

    # Germany UBA 2023 is direct CO2 emissions
    de_preset = get_grid_intensity_preset("DE")
    assert de_preset is not None
    assert de_preset.provenance.metric == "CO2"
    assert de_preset.intensity_g_per_kwh == 380.0

    # UK DESNZ 2023 is CO2e electricity generation factor
    uk_preset = get_grid_intensity_preset("UK")
    assert uk_preset is not None
    assert uk_preset.provenance.metric == "CO2e"
    assert uk_preset.intensity_g_per_kwh == 177.00
    assert uk_preset.provenance.applicable_period == "2023"
    assert uk_preset.provenance.description is not None
    assert "generation factor" in uk_preset.provenance.description

    # India CEA 2023 is CO2-only
    in_preset = get_grid_intensity_preset("IN")
    assert in_preset is not None
    assert in_preset.provenance.metric == "CO2"
    assert in_preset.intensity_g_per_kwh == 716.0


def test_epa_egrid_2022_unit_conversions_and_co2_metric():
    """
    Verifies that US EPA eGRID 2022 presets accurately convert lb CO2/MWh to g/kWh:
      1 lb = 0.45359237 kg = 453.59237 g
      1 MWh = 1000 kWh
      Multiplier: 0.45359237 g/kWh per lb/MWh

      US National: 823.1 lb CO2/MWh * 0.45359237 = 373.35188 g/kWh -> 373.35 g/kWh
      CAMX (California): 497.4 lb CO2/MWh * 0.45359237 = 225.61684 g/kWh -> 225.62 g/kWh

    Both are net generation output rates and CO2-only (not CO2e).
    """
    lb_to_kg = 0.45359237
    us_raw_lb_per_mwh = 823.1
    ca_raw_lb_per_mwh = 497.4

    expected_us_g_per_kwh = round(us_raw_lb_per_mwh * lb_to_kg, 2)
    expected_ca_g_per_kwh = round(ca_raw_lb_per_mwh * lb_to_kg, 2)

    assert expected_us_g_per_kwh == 373.35
    assert expected_ca_g_per_kwh == 225.62

    us_preset = get_grid_intensity_preset("US_EPA_EGRID_2022")
    ca_preset = get_grid_intensity_preset("US_CA_CAMX_EPA_2022")

    assert us_preset is not None
    assert ca_preset is not None
    assert us_preset.intensity_g_per_kwh == 373.35
    assert us_preset.provenance.metric == "CO2"
    assert us_preset.provenance.description is not None
    assert "generation" in us_preset.provenance.description.lower()

    assert ca_preset.intensity_g_per_kwh == 225.62
    assert ca_preset.provenance.metric == "CO2"
    assert ca_preset.provenance.description is not None
    assert "generation" in ca_preset.provenance.description.lower()


def test_carbon_comparison_summary_displays_correct_metric():
    """
    Verifies that CarbonComparison summary strings dynamically display gCO2
    when metric is CO2, and gCO2e when metric is CO2e.
    """
    grid_co2 = CarbonIntensityConfig(
        intensity_g_per_kwh=373.35,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022",
            region="US",
            applicable_period="2022",
            metric="CO2",
        ),
    )
    c1_co2 = CarbonEmission(status="estimated", metric="CO2", g_co2e=10.0, kg_co2e=0.01, grid_intensity=grid_co2)
    c2_co2 = CarbonEmission(status="estimated", metric="CO2", g_co2e=5.0, kg_co2e=0.005, grid_intensity=grid_co2)

    comp_co2 = compare_carbon(c1_co2, c2_co2)
    assert comp_co2.is_valid_comparison is True
    assert "5.000000 gCO2" in comp_co2.comparison_summary
    assert "gCO2e" not in comp_co2.comparison_summary

    grid_co2e = CarbonIntensityConfig(
        intensity_g_per_kwh=32.4,
        provenance=CarbonIntensityProvenance(
            source="RTE France 2023",
            region="FR",
            applicable_period="2023",
            metric="CO2e",
        ),
    )
    c1_co2e = CarbonEmission(status="estimated", metric="CO2e", g_co2e=10.0, kg_co2e=0.01, grid_intensity=grid_co2e)
    c2_co2e = CarbonEmission(status="estimated", metric="CO2e", g_co2e=5.0, kg_co2e=0.005, grid_intensity=grid_co2e)

    comp_co2e = compare_carbon(c1_co2e, c2_co2e)
    assert comp_co2e.is_valid_comparison is True
    assert "5.000000 gCO2e" in comp_co2e.comparison_summary


# ─────────────────────────────────────────────────────────────
#  9. Zero and Unusually Large Input Values
# ─────────────────────────────────────────────────────────────

def test_zero_execution_duration_handling():
    """Zero execution duration should result in zero energy without division-by-zero errors."""
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=0.0),
        resources=make_resource_stats(cpu_pct=50.0),
        iterations_requested=5,
        iterations_completed=5,
    )
    power_model = PowerModelConfig(cpu_tdp_watts=65.0)
    energy = estimate_from_model(bench_result, power_model, duration_seconds=0.0)

    assert energy.status == "estimated"
    assert energy.joules == 0.0
    assert energy.kwh == 0.0

    # Carbon from zero energy
    grid = make_carbon_intensity_config()
    carbon = estimate_carbon(energy, grid)
    assert carbon.status == "estimated"
    assert carbon.g_co2e == 0.0
    assert carbon.kg_co2e == 0.0


def test_unusually_large_values_handling():
    """Very large values (megawatt-scale / gigajoule) must compute without numerical errors."""
    large_joules = 1e12  # 1 Terajoule
    res = estimate_from_measurement(measured_joules=large_joules, duration_seconds=10000.0)
    assert res.status == "measured"
    assert res.joules == 1e12
    assert res.kwh == pytest.approx(1e12 / JOULES_PER_KWH)

    grid = make_carbon_intensity_config(intensity=500.0)
    carbon = estimate_carbon(res, grid)
    assert carbon.status == "estimated"
    assert carbon.g_co2e is not None
    assert carbon.kg_co2e is not None
    assert carbon.g_co2e > 0.0
    assert carbon.kg_co2e == pytest.approx(carbon.g_co2e / 1000.0)


# ─────────────────────────────────────────────────────────────
#  10. Unavailable Measurement Handling
# ─────────────────────────────────────────────────────────────

def test_benchmark_runtime_error_yields_unavailable_energy():
    """When a candidate encounters runtime errors, energy estimation returns unavailable."""
    failed_result = BenchmarkRunResult(
        status="runtime_error",
        error_message="ZeroDivisionError: division by zero",
        iterations_requested=5,
        iterations_completed=0,
    )
    power_model = PowerModelConfig(cpu_tdp_watts=65.0)
    energy = estimate_from_model(failed_result, power_model)

    assert energy.status == "unavailable"
    assert energy.joules is None
    assert "status is 'runtime_error'" in (energy.explanation or "")


def test_benchmark_timeout_yields_unavailable_energy():
    """When candidate times out, energy estimation returns unavailable."""
    timeout_result = BenchmarkRunResult(
        status="timeout",
        error_message="Process timed out",
        iterations_requested=5,
        iterations_completed=0,
    )
    power_model = PowerModelConfig(cpu_tdp_watts=65.0)
    energy = estimate_from_model(timeout_result, power_model)

    assert energy.status == "unavailable"
    assert energy.joules is None


# ─────────────────────────────────────────────────────────────
#  11. CLI Integration Tests
# ─────────────────────────────────────────────────────────────

def test_cli_benchmark_with_power_model_and_grid_preset():
    """Tests CLI benchmark command with --cpu-power and --grid-preset flags."""
    code = "sum(i for i in range(5000))"
    res = run_cli(
        "benchmark",
        "--code", code,
        "--iterations", "3",
        "--warmup", "1",
        "--cpu-power", "65.0",
        "--cpu-idle-power", "10.0",
        "--grid-preset", "US-CA",
    )

    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data["status"] == "success"

    # Verify energy in output
    assert "energy" in data and data["energy"] is not None
    assert data["energy"]["status"] in ("estimated", "unavailable")

    # Verify carbon in output
    assert "carbon" in data and data["carbon"] is not None
    assert data["carbon"]["status"] in ("estimated", "unavailable")
    if data["carbon"]["status"] == "estimated":
        assert "CAMX" in data["carbon"]["grid_intensity"]["provenance"]["region"]
        assert data["carbon"]["grid_intensity"]["provenance"]["metric"] == "CO2"


def test_cli_benchmark_grid_intensity_without_provenance_rejected():
    """Tests that CLI rejects --grid-intensity if provenance flags are omitted."""
    res = run_cli(
        "benchmark",
        "--code", "x = 1 + 1",
        "--grid-intensity", "400.0",
        # Missing --grid-source, --grid-region, --grid-period!
    )

    assert res.returncode == 1
    assert "requires complete provenance metadata" in res.stderr



# ==============================================================================
#  12. Verification of Mathematical Invariants & Explicit Conversions
# ==============================================================================

def test_exact_cpu_power_linear_scaling_formula():
    """
    Verifies exact CPU power model:
      Pcpu = Pcpu_idle + min(CPU_utilization / 100, 1.0) * (Pcpu_TDP - Pcpu_idle)
      TDP = 50.0W, Idle = 10.0W, Active Range = 40.0W
      util = 40.0% -> Pcpu = 10.0 + 0.40 * 40.0 = 26.0W
      duration = 2.0s (2000.0 ms)
      E_cpu = 26.0W * 2.0s = 52.0 Joules
    """
    power_model = PowerModelConfig(cpu_tdp_watts=50.0, cpu_idle_watts=10.0)
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=2000.0),
        resources=make_resource_stats(cpu_pct=40.0, peak_mem_mb=100.0),
    )
    energy = estimate_from_model(bench_result, power_model)
    assert energy.status == "estimated"
    assert energy.joules is not None
    assert abs(energy.joules - 52.0) < 1e-4
    assert energy.duration_seconds == 2.0


def test_exact_memory_power_ddr4_default():
    """
    Verifies memory power model with documented DDR4 default of 0.38 W/GB:
      Pmem = Pmem_per_gb * Memory_GB
      Peak RSS = 2048 MB = 2.0 GB
      Pmem = 0.38 W/GB * 2.0 GB = 0.76 W
      duration = 1.0s (1000.0 ms)
      E_mem = 0.76 Joules
    """
    power_model = PowerModelConfig(
        cpu_tdp_watts=50.0,
        cpu_idle_watts=10.0,
        memory_power_watts_per_gb=0.38,
    )
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=1000.0),
        resources=make_resource_stats(cpu_pct=0.0, peak_mem_mb=2048.0),
    )
    energy = estimate_from_model(bench_result, power_model)
    assert energy.status == "estimated"
    assert energy.memory_joules is not None
    assert abs(energy.memory_joules - 0.76) < 1e-4
    # Total energy: CPU idle (10W * 1s) + RAM (0.76W * 1s) = 10.76 Joules
    assert energy.joules is not None
    assert abs(energy.joules - 10.76) < 1e-4


def test_milliseconds_to_seconds_conversion():
    """Verifies duration calculation: t = median_ms / 1000.0."""
    power_model = PowerModelConfig(cpu_tdp_watts=65.0, cpu_idle_watts=0.0)
    bench_result = BenchmarkRunResult(
        status="success",
        timing=make_timing_stats(median_ms=2500.0),
        resources=make_resource_stats(cpu_pct=100.0),
    )
    energy = estimate_from_model(bench_result, power_model)
    assert energy.duration_seconds == 2.5
    # 65.0W * 2.5s = 162.5 Joules
    assert energy.joules is not None
    assert abs(energy.joules - 162.5) < 1e-4


def test_joules_to_kwh_conversion():
    """Verifies conversion: E_kWh = E_J / 3,600,000.0."""
    # 7,200,000 Joules = exactly 2.0 kWh
    energy = estimate_from_measurement(measured_joules=7_200_000.0, duration_seconds=10.0)
    assert energy.status == "measured"
    assert energy.joules == 7_200_000.0
    assert energy.kwh is not None
    assert abs(energy.kwh - 2.0) < 1e-9


def test_carbon_calculation_and_grams_to_kg():
    """
    Verifies carbon calculation:
      CO2_g = E_kWh * grid_intensity
      CO2_kg = CO2_g / 1,000.0
    """
    energy = estimate_from_measurement(measured_joules=3_600_000.0)  # exactly 1.0 kWh
    grid = make_carbon_intensity_config(intensity=500.0)
    carbon = estimate_carbon(energy, grid)
    assert carbon.status == "estimated"
    assert carbon.g_co2e == 500.0
    assert carbon.kg_co2e == 0.5


def test_percentage_savings_formula_and_zero_energy():
    """
    Verifies energy comparison savings:
      Energy saved = Original - Optimized
      Savings % = ((Original - Optimized) / Original) * 100
      If Original is 0.0 J, savings % is 0.0 without ZeroDivisionError.
    """
    e_orig = estimate_from_measurement(measured_joules=100.0)
    e_opt = estimate_from_measurement(measured_joules=40.0)
    comp = compare_energy(e_orig, e_opt)
    assert comp.is_valid_comparison is True
    assert comp.energy_savings_joules is not None and comp.energy_savings_percent is not None
    assert abs(comp.energy_savings_joules - 60.0) < 1e-4
    assert abs(comp.energy_savings_percent - 60.0) < 1e-2

    # Zero energy original: must avoid division by zero
    e_zero = estimate_from_measurement(measured_joules=0.0)
    comp_zero = compare_energy(e_zero, e_zero)
    assert comp_zero.is_valid_comparison is True
    assert comp_zero.energy_savings_joules == 0.0
    assert comp_zero.energy_savings_percent == 0.0


def test_india_regional_preset_registry_and_aliases():
    """Verifies lookup of India grid preset via code and alias with provenance."""
    preset_in = get_grid_intensity_preset("IN")
    preset_india = get_grid_intensity_preset("INDIA")
    assert preset_in is not None
    assert preset_india is not None
    assert preset_in == preset_india
    assert preset_in.intensity_g_per_kwh == 716.0
    assert preset_in.provenance.region == "IN"
    assert preset_in.provenance.metric == "CO2"
    assert "Central Electricity Authority" in preset_in.provenance.source
