"""
Energy Consumption and Carbon Emission Estimator for GreenCode AI (Member 2 Milestone 3).

Provides:
- Direct measured energy evaluation (when hardware counters or power meters provide readings).
- Model-based energy estimation using explicit hardware power profiles (CPU TDP, idle power, RAM power).
- Strict defensible reporting: never fabricates CPU, memory, or energy values; missing data yields 'unavailable'.
- Carbon emission estimation driven by grid carbon intensity requiring mandatory provenance metadata.
- Unit conversions: Joules <-> kWh, gCO2/gCO2e <-> kgCO2/kgCO2e.
- Comparative energy and carbon evaluation between original and optimized candidates.
"""
from __future__ import annotations

import math
from typing import Optional

from services.analysis.schemas import (
    BenchmarkComparison,
    BenchmarkRunResult,
    CarbonComparison,
    CarbonEmission,
    CarbonIntensityConfig,
    EnergyComparison,
    EnergyConsumption,
    PowerModelConfig,
)

# Standard Physical & Environmental Conversion Constants
JOULES_PER_KWH: float = 3_600_000.0
GRAMS_PER_KG: float = 1_000.0


def get_calibrated_default_power_model() -> PowerModelConfig:
    """
    Returns a defensible, empirical baseline power profile when the user has not
    explicitly overridden cpu_tdp_watts in settings.
    Based on typical mobile/desktop CPU TDP (45.0 W) and baseline idle power (5.0 W),
    with standard DDR4/DDR5 DRAM factor (0.3725 W/GB).
    Always yields 'estimated' (model_based) status, never 'measured'.
    """
    return PowerModelConfig(
        cpu_tdp_watts=45.0,
        cpu_idle_watts=5.0,
        memory_power_watts_per_gb=0.3725,
    )


def estimate_from_measurement(
    measured_joules: float,
    duration_seconds: Optional[float] = None,
) -> EnergyConsumption:
    """
    Evaluates energy from an actual hardware measurement source (e.g. RAPL, power meter).
    Returns 'measured' status. Strictly distinguishes measured readings from model estimates.
    """
    if measured_joules is None or not math.isfinite(measured_joules) or measured_joules < 0.0:
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            joules=None,
            kwh=None,
            duration_seconds=duration_seconds,
            explanation="Measured energy must be a non-negative numeric value.",
        )

    kwh_val = measured_joules / JOULES_PER_KWH
    return EnergyConsumption(
        status="measured",
        method="measured",
        joules=round(float(measured_joules), 8),
        kwh=round(float(kwh_val), 12),
        cpu_joules=None,
        memory_joules=None,
        duration_seconds=round(float(duration_seconds), 6) if duration_seconds is not None else None,
        explanation="Direct hardware energy measurement.",
    )


def estimate_from_model(
    benchmark_result: BenchmarkRunResult,
    power_model: Optional[PowerModelConfig],
    duration_seconds: Optional[float] = None,
) -> EnergyConsumption:
    """
    Estimates energy consumption using an explicit hardware power model and empirical benchmark metrics.

    FORMULA:
      Duration (s) = timing.median_ms / 1000.0 (or explicit duration)
      P_active = cpu_tdp_watts - cpu_idle_watts
      P_cpu = cpu_idle_watts + P_active * (cpu_percent / 100.0)
      E_cpu = P_cpu * Duration

      If memory modeled:
        P_ram = (peak_memory_mb / 1024.0) * memory_power_watts_per_gb
        E_ram = P_ram * Duration

      E_total (Joules) = E_cpu + E_ram
      E_total (kWh) = E_total (Joules) / 3,600,000.0

    DEFENSIBILITY RULES:
      - If benchmark did not succeed -> 'unavailable'.
      - If power_model is not provided -> 'unavailable'.
      - If CPU measurement is unavailable -> 'unavailable' (never fabricates CPU utilization).
      - If power model requires memory but memory is unavailable -> 'unavailable'.
    """
    if power_model is None:
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            explanation="No power model configuration provided (required power configuration missing: cpu_tdp_watts. Configure greencode.cpuTdpWatts; CPU TDP cannot be inferred reliably from the benchmark process).",
        )

    if benchmark_result.status != "success":
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            explanation=f"Cannot estimate energy: benchmark status is '{benchmark_result.status}' (expected 'success').",
        )

    # Validate duration
    if duration_seconds is None:
        if benchmark_result.timing is None or benchmark_result.timing.median_ms is None:
            return EnergyConsumption(
                status="unavailable",
                method="unavailable",
                explanation="Benchmark execution timing is missing; cannot compute execution duration.",
            )
        duration_seconds = benchmark_result.timing.median_ms / 1000.0

    if not math.isfinite(duration_seconds) or duration_seconds < 0.0:
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            explanation=f"Invalid execution duration: {duration_seconds}s (must be non-negative).",
        )

    # Check CPU resource availability
    if (
        benchmark_result.resources is None
        or benchmark_result.resources.cpu_status == "unavailable"
        or benchmark_result.resources.cpu_percent is None
    ):
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            duration_seconds=round(float(duration_seconds), 6),
            explanation="CPU utilization measurement is unavailable; cannot compute model-based energy without fabricating CPU metrics.",
        )

    # Validate power model levels
    if power_model.cpu_idle_watts > power_model.cpu_tdp_watts:
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            duration_seconds=round(float(duration_seconds), 6),
            explanation=f"Invalid power model: cpu_idle_watts ({power_model.cpu_idle_watts}W) exceeds cpu_tdp_watts ({power_model.cpu_tdp_watts}W).",
        )

    if not all(math.isfinite(value) for value in (power_model.cpu_tdp_watts, power_model.cpu_idle_watts)):
        return EnergyConsumption(
            status="unavailable", method="unavailable", duration_seconds=round(float(duration_seconds), 6),
            explanation="Invalid power model: CPU TDP and idle power must be finite watt values.",
        )
    if power_model.memory_power_watts_per_gb is not None and (
        not math.isfinite(power_model.memory_power_watts_per_gb)
        or power_model.memory_power_watts_per_gb < 0.0
    ):
        return EnergyConsumption(
            status="unavailable", method="unavailable", duration_seconds=round(float(duration_seconds), 6),
            explanation="Invalid power model: memory power factor must be a finite non-negative W/GB value.",
        )

    cpu_pct = benchmark_result.resources.cpu_percent
    if not math.isfinite(cpu_pct):
        return EnergyConsumption(
            status="unavailable", method="unavailable", duration_seconds=round(float(duration_seconds), 6),
            explanation="CPU utilization measurement is not finite; cannot estimate energy.",
        )
    p_cpu_active_range = power_model.cpu_tdp_watts - power_model.cpu_idle_watts

    # MULTI-CORE HANDLING & UTILIZATION CLAMPING:
    # On multi-core systems, OS tools (such as psutil) report cumulative CPU percentage
    # across all logical cores, which can exceed 100% (e.g. 200% for two saturated cores,
    # 400% for four cores). Under our single-package power model, `cpu_tdp_watts` represents
    # the maximum rated thermal design power of the entire physical CPU package under full load.
    # Therefore, effective processor utilization is clamped to [0.0, 100.0]%, and calculated
    # CPU power is strictly bounded between cpu_idle_watts and cpu_tdp_watts.
    effective_pct = min(100.0, max(0.0, cpu_pct))
    raw_cpu_power = power_model.cpu_idle_watts + p_cpu_active_range * (effective_pct / 100.0)
    cpu_power_w = min(power_model.cpu_tdp_watts, max(power_model.cpu_idle_watts, raw_cpu_power))
    cpu_joules = cpu_power_w * duration_seconds

    # Memory Component
    mem_joules: Optional[float] = None
    if power_model.memory_power_watts_per_gb is not None:
        if power_model.memory_power_watts_per_gb == 0.0:
            mem_joules = 0.0
        else:
            if (
                benchmark_result.resources is None
                or benchmark_result.resources.memory_status == "unavailable"
                or benchmark_result.resources.peak_memory_mb is None
            ):
                return EnergyConsumption(
                    status="unavailable",
                    method="unavailable",
                    duration_seconds=round(float(duration_seconds), 6),
                    explanation="Memory measurement is unavailable; power model explicitly requires memory metrics.",
                )
            ram_gb = benchmark_result.resources.peak_memory_mb / 1024.0
            mem_power_w = ram_gb * power_model.memory_power_watts_per_gb
            mem_joules = mem_power_w * duration_seconds

    total_joules = cpu_joules + (mem_joules if mem_joules is not None else 0.0)
    total_kwh = total_joules / JOULES_PER_KWH

    if cpu_pct > 100.0:
        cpu_narrative = (
            f"CPU {cpu_power_w:.2f}W (clamped to 100.0% from {cpu_pct:.1f}% multi-core, "
            f"TDP {power_model.cpu_tdp_watts}W, Idle {power_model.cpu_idle_watts}W)"
        )
    else:
        cpu_narrative = (
            f"CPU {cpu_power_w:.2f}W ({cpu_pct:.1f}% util, "
            f"TDP {power_model.cpu_tdp_watts}W, Idle {power_model.cpu_idle_watts}W)"
        )

    exp_details = [f"Model-based estimate: {cpu_narrative} over {duration_seconds:.6f}s"]
    if power_model.memory_power_watts_per_gb == 0.0:
        exp_details.append("DRAM 0.00000000J (configured 0 W/GB)")
    elif mem_joules is not None and benchmark_result.resources.peak_memory_mb is not None:
        exp_details.append(
            f"DRAM {mem_joules:.8f}J ({benchmark_result.resources.peak_memory_mb:.2f}MB @ {power_model.memory_power_watts_per_gb}W/GB)"
        )
    else:
        exp_details.append("memory energy excluded because no memory power factor was configured")

    return EnergyConsumption(
        status="estimated",
        method="model_based",
        joules=round(float(total_joules), 8),
        kwh=round(float(total_kwh), 12),
        cpu_joules=round(float(cpu_joules), 8),
        memory_joules=round(float(mem_joules), 8) if mem_joules is not None else None,
        duration_seconds=round(float(duration_seconds), 6),
        explanation=(
            "; ".join(exp_details)
            + "; includes the configured CPU idle-power baseline during the measured interval and is not an incremental, program-attributable energy measurement"
        ),
    )


def estimate_carbon(
    energy: Optional[EnergyConsumption],
    grid_intensity: Optional[CarbonIntensityConfig],
) -> CarbonEmission:
    """
    Calculates estimated carbon emissions using energy consumption and a configurable
    grid carbon intensity with mandatory provenance.

    FORMULA:
      Emissions (gCO2 / gCO2e) = Energy (kWh) * Grid Intensity (gCO2/kWh or gCO2e/kWh)
      Emissions (kgCO2 / kgCO2e) = Emissions (gCO2 / gCO2e) / 1,000.0

    PROVENANCE REQUIREMENTS:
      The grid intensity config MUST contain non-empty source, region, and applicable_period.
      Universal undocumented intensity values are strictly forbidden.
    """
    if grid_intensity is None:
        return CarbonEmission(
            status="unavailable",
            g_co2e=None,
            kg_co2e=None,
            grid_intensity=None,
            explanation="Grid carbon intensity configuration is missing or unavailable.",
        )

    if energy is None or energy.status == "unavailable" or energy.kwh is None:
        return CarbonEmission(
            status="unavailable",
            g_co2e=None,
            kg_co2e=None,
            grid_intensity=grid_intensity,
            explanation="Energy consumption is unavailable; cannot calculate carbon emissions.",
        )

    # Validate provenance completeness
    prov = getattr(grid_intensity, "provenance", None)
    if (
        prov is None
        or not getattr(prov, "source", "").strip()
        or not getattr(prov, "region", "").strip()
        or not getattr(prov, "applicable_period", "").strip()
    ):
        return CarbonEmission(
            status="unavailable",
            g_co2e=None,
            kg_co2e=None,
            grid_intensity=grid_intensity,
            explanation="Carbon intensity provenance is invalid or incomplete (source, region, and applicable_period are all required).",
        )

    metric_label = prov.metric

    if not math.isfinite(grid_intensity.intensity_g_per_kwh) or grid_intensity.intensity_g_per_kwh <= 0.0:
        return CarbonEmission(
            status="unavailable",
            g_co2e=None,
            kg_co2e=None,
            grid_intensity=grid_intensity,
            explanation=f"Grid carbon intensity must be positive (got {grid_intensity.intensity_g_per_kwh} g{metric_label}/kWh).",
        )

    g_co2e = energy.kwh * grid_intensity.intensity_g_per_kwh
    kg_co2e = g_co2e / GRAMS_PER_KG

    return CarbonEmission(
        status="estimated",
        metric=metric_label,
        g_co2e=round(float(g_co2e), 8),
        kg_co2e=round(float(kg_co2e), 11),
        grid_intensity=grid_intensity,
        explanation=(
            f"Estimated using {grid_intensity.intensity_g_per_kwh} g{metric_label}/kWh "
            f"({prov.source}, region '{prov.region}', period '{prov.applicable_period}', metric '{metric_label}')."
        ),
    )


def compare_energy(
    original_energy: Optional[EnergyConsumption],
    optimized_energy: Optional[EnergyConsumption],
) -> EnergyComparison:
    """
    Compares energy consumption between original and optimized candidates.
    Calculates savings only when both measurements are valid.
    """
    if (
        original_energy is None
        or optimized_energy is None
        or original_energy.status == "unavailable"
        or optimized_energy.status == "unavailable"
        or original_energy.joules is None
        or optimized_energy.joules is None
        or original_energy.kwh is None
        or optimized_energy.kwh is None
    ):
        failures = []
        if original_energy is None or original_energy.status == "unavailable":
            failures.append("original energy unavailable")
        if optimized_energy is None or optimized_energy.status == "unavailable":
            failures.append("optimized energy unavailable")

        return EnergyComparison(
            is_valid_comparison=False,
            original_energy=original_energy or EnergyConsumption(status="unavailable", method="unavailable"),
            optimized_energy=optimized_energy or EnergyConsumption(status="unavailable", method="unavailable"),
            energy_savings_joules=None,
            energy_savings_kwh=None,
            energy_savings_percent=None,
            comparison_summary=f"Energy comparison invalid: {', '.join(failures)}.",
        )

    # Incompatible evaluation methods: cannot compare measured readings against model estimates
    if original_energy.method != optimized_energy.method or original_energy.status != optimized_energy.status:
        return EnergyComparison(
            is_valid_comparison=False,
            original_energy=original_energy,
            optimized_energy=optimized_energy,
            energy_savings_joules=None,
            energy_savings_kwh=None,
            energy_savings_percent=None,
            comparison_summary=(
                f"Energy comparison invalid: incompatible evaluation methods "
                f"(original is '{original_energy.method}', optimized is '{optimized_energy.method}'). "
                f"Comparing empirical hardware readings against model estimates is scientifically invalid."
            ),
        )

    savings_joules = round(original_energy.joules - optimized_energy.joules, 8)
    savings_kwh = round(original_energy.kwh - optimized_energy.kwh, 12)

    if original_energy.joules > 0.0:
        savings_pct = round(((original_energy.joules - optimized_energy.joules) / original_energy.joules) * 100.0, 2)
    else:
        savings_pct = 0.0

    if savings_joules > 0.0:
        summary = f"Energy reduced by {savings_pct:+.1f}% ({original_energy.joules:.6f} J -> {optimized_energy.joules:.6f} J, saved {savings_joules:.6f} J)."
    elif savings_joules < 0.0:
        summary = f"Energy increased by {-savings_pct:.1f}% ({original_energy.joules:.6f} J -> {optimized_energy.joules:.6f} J, regression of {-savings_joules:.6f} J)."
    else:
        summary = f"Energy unchanged ({original_energy.joules:.6f} J)."

    return EnergyComparison(
        is_valid_comparison=True,
        original_energy=original_energy,
        optimized_energy=optimized_energy,
        energy_savings_joules=savings_joules,
        energy_savings_kwh=savings_kwh,
        energy_savings_percent=savings_pct,
        comparison_summary=summary,
    )


def compare_carbon(
    original_carbon: Optional[CarbonEmission],
    optimized_carbon: Optional[CarbonEmission],
) -> CarbonComparison:
    """
    Compares carbon emissions between original and optimized candidates.
    Calculates savings only when both estimates are valid, use the same grid-intensity
    factor, share compatible provenance metadata, and each candidate's emission metric
    matches its own grid provenance metric.
    """
    if (
        original_carbon is None
        or optimized_carbon is None
        or original_carbon.status == "unavailable"
        or optimized_carbon.status == "unavailable"
        or original_carbon.g_co2e is None
        or optimized_carbon.g_co2e is None
        or original_carbon.kg_co2e is None
        or optimized_carbon.kg_co2e is None
    ):
        failures = []
        if original_carbon is None or original_carbon.status == "unavailable":
            failures.append("original carbon unavailable")
        if optimized_carbon is None or optimized_carbon.status == "unavailable":
            failures.append("optimized carbon unavailable")

        return CarbonComparison(
            is_valid_comparison=False,
            original_carbon=original_carbon or CarbonEmission(status="unavailable"),
            optimized_carbon=optimized_carbon or CarbonEmission(status="unavailable"),
            carbon_savings_gco2e=None,
            carbon_savings_kgco2e=None,
            carbon_savings_percent=None,
            comparison_summary=f"Carbon comparison invalid: {', '.join(failures)}.",
        )

    # Validate that both candidates specify grid intensity
    orig_grid = original_carbon.grid_intensity
    opt_grid = optimized_carbon.grid_intensity
    if orig_grid is None or opt_grid is None:
        return CarbonComparison(
            is_valid_comparison=False,
            original_carbon=original_carbon,
            optimized_carbon=optimized_carbon,
            carbon_savings_gco2e=None,
            carbon_savings_kgco2e=None,
            carbon_savings_percent=None,
            comparison_summary="Carbon comparison invalid: grid intensity configuration missing from one or both candidates.",
        )

    orig_prov = getattr(orig_grid, "provenance", None)
    opt_prov = getattr(opt_grid, "provenance", None)

    # Validate that each candidate's emission metric matches its own grid provenance metric
    orig_prov_metric = getattr(orig_prov, "metric", None) if orig_prov else None
    opt_prov_metric = getattr(opt_prov, "metric", None) if opt_prov else None

    internal_metric_mismatches = []
    if orig_prov_metric is not None and original_carbon.metric != orig_prov_metric:
        internal_metric_mismatches.append(
            f"original candidate emission metric '{original_carbon.metric}' does not match its grid provenance metric '{orig_prov_metric}'"
        )
    if opt_prov_metric is not None and optimized_carbon.metric != opt_prov_metric:
        internal_metric_mismatches.append(
            f"optimized candidate emission metric '{optimized_carbon.metric}' does not match its grid provenance metric '{opt_prov_metric}'"
        )

    if internal_metric_mismatches:
        return CarbonComparison(
            is_valid_comparison=False,
            original_carbon=original_carbon,
            optimized_carbon=optimized_carbon,
            carbon_savings_gco2e=None,
            carbon_savings_kgco2e=None,
            carbon_savings_percent=None,
            comparison_summary=(
                f"Carbon comparison invalid: candidate emission metric does not match its own grid provenance metric "
                f"({'; '.join(internal_metric_mismatches)})."
            ),
        )

    # Check for identical grid carbon intensity factor
    if orig_grid.intensity_g_per_kwh != opt_grid.intensity_g_per_kwh:
        return CarbonComparison(
            is_valid_comparison=False,
            original_carbon=original_carbon,
            optimized_carbon=optimized_carbon,
            carbon_savings_gco2e=None,
            carbon_savings_kgco2e=None,
            carbon_savings_percent=None,
            comparison_summary=(
                f"Carbon comparison invalid: grid carbon intensity factor mismatch "
                f"({orig_grid.intensity_g_per_kwh} g/kWh vs {opt_grid.intensity_g_per_kwh} g/kWh)."
            ),
        )

    # Check for compatible provenance metadata between candidates
    if orig_prov and opt_prov:
        prov_mismatches = []
        if orig_prov.source != opt_prov.source:
            prov_mismatches.append(f"source ('{orig_prov.source}' vs '{opt_prov.source}')")
        if orig_prov.region != opt_prov.region:
            prov_mismatches.append(f"region ('{orig_prov.region}' vs '{opt_prov.region}')")
        if orig_prov.applicable_period != opt_prov.applicable_period:
            prov_mismatches.append(f"period ('{orig_prov.applicable_period}' vs '{opt_prov.applicable_period}')")
        if getattr(orig_prov, "metric", "CO2e") != getattr(opt_prov, "metric", "CO2e"):
            prov_mismatches.append(f"metric ('{orig_prov.metric}' vs '{opt_prov.metric}')")

        if prov_mismatches:
            return CarbonComparison(
                is_valid_comparison=False,
                original_carbon=original_carbon,
                optimized_carbon=optimized_carbon,
                carbon_savings_gco2e=None,
                carbon_savings_kgco2e=None,
                carbon_savings_percent=None,
                comparison_summary=(
                    f"Carbon comparison invalid: incompatible grid provenance metadata ({'; '.join(prov_mismatches)})."
                ),
            )

    # Ensure candidate emission metrics match each other
    if original_carbon.metric != optimized_carbon.metric:
        return CarbonComparison(
            is_valid_comparison=False,
            original_carbon=original_carbon,
            optimized_carbon=optimized_carbon,
            carbon_savings_gco2e=None,
            carbon_savings_kgco2e=None,
            carbon_savings_percent=None,
            comparison_summary=(
                f"Carbon comparison invalid: candidate emission metric mismatch "
                f"('{original_carbon.metric}' vs '{optimized_carbon.metric}')."
            ),
        )

    savings_g = round(original_carbon.g_co2e - optimized_carbon.g_co2e, 8)
    savings_kg = round(original_carbon.kg_co2e - optimized_carbon.kg_co2e, 11)
    metric_label = original_carbon.metric

    if original_carbon.g_co2e > 0.0:
        savings_pct = round(((original_carbon.g_co2e - optimized_carbon.g_co2e) / original_carbon.g_co2e) * 100.0, 2)
    else:
        savings_pct = 0.0

    if savings_g > 0.0:
        summary = (
            f"Carbon emissions reduced by {savings_pct:+.1f}% "
            f"({original_carbon.g_co2e:.6f} g{metric_label} -> {optimized_carbon.g_co2e:.6f} g{metric_label}, "
            f"saved {savings_g:.6f} g{metric_label})."
        )
    elif savings_g < 0.0:
        summary = (
            f"Carbon emissions increased by {-savings_pct:.1f}% "
            f"({original_carbon.g_co2e:.6f} g{metric_label} -> {optimized_carbon.g_co2e:.6f} g{metric_label}, "
            f"regression of {-savings_g:.6f} g{metric_label})."
        )
    else:
        summary = f"Carbon emissions unchanged ({original_carbon.g_co2e:.6f} g{metric_label})."

    return CarbonComparison(
        is_valid_comparison=True,
        original_carbon=original_carbon,
        optimized_carbon=optimized_carbon,
        carbon_savings_gco2e=savings_g,
        carbon_savings_kgco2e=savings_kg,
        carbon_savings_percent=savings_pct,
        comparison_summary=summary,
    )


class EnergyEstimator:
    """
    Unified Energy Consumption and Carbon Emission Estimator.
    Manages hardware power profiles, grid intensity provenance, and comparative analysis.
    """

    def __init__(
        self,
        power_model: Optional[PowerModelConfig] = None,
        carbon_intensity: Optional[CarbonIntensityConfig] = None,
    ) -> None:
        self.power_model = power_model
        self.carbon_intensity = carbon_intensity

    def estimate_benchmark_energy(
        self,
        result: BenchmarkRunResult,
        measured_joules: Optional[float] = None,
        duration_seconds: Optional[float] = None,
    ) -> EnergyConsumption:
        """
        Estimates or records energy for a benchmark run result.
        Prefers direct measurement if supplied, otherwise delegates to model-based estimation.
        """
        if measured_joules is not None:
            return estimate_from_measurement(measured_joules, duration_seconds=duration_seconds)
        if self.power_model is not None:
            return estimate_from_model(result, self.power_model, duration_seconds=duration_seconds)
        return EnergyConsumption(
            status="unavailable",
            method="unavailable",
            explanation="No hardware power model or direct measurement provided.",
        )

    def estimate_benchmark_carbon(
        self,
        energy: EnergyConsumption,
    ) -> CarbonEmission:
        """Calculates carbon emissions for the given energy consumption."""
        return estimate_carbon(energy, self.carbon_intensity)

    def attach_to_result(
        self,
        result: BenchmarkRunResult,
        measured_joules: Optional[float] = None,
        duration_seconds: Optional[float] = None,
    ) -> BenchmarkRunResult:
        """
        Computes energy and carbon metrics and attaches them directly to the BenchmarkRunResult.
        """
        energy = self.estimate_benchmark_energy(result, measured_joules=measured_joules, duration_seconds=duration_seconds)
        carbon = self.estimate_benchmark_carbon(energy)
        result.energy = energy
        result.carbon = carbon
        return result

    def attach_to_comparison(
        self,
        comparison: BenchmarkComparison,
        orig_measured_joules: Optional[float] = None,
        opt_measured_joules: Optional[float] = None,
    ) -> BenchmarkComparison:
        """
        Evaluates energy, carbon, and comparisons for both original and optimized candidates.
        """
        self.attach_to_result(comparison.original, measured_joules=orig_measured_joules)
        self.attach_to_result(comparison.optimized, measured_joules=opt_measured_joules)
        comparison.energy_comparison = compare_energy(comparison.original.energy, comparison.optimized.energy)
        comparison.carbon_comparison = compare_carbon(comparison.original.carbon, comparison.optimized.carbon)
        return comparison

