"""
Energy & Operational Carbon Impact Estimators inspired by Software Carbon Intensity (SCI) framework
"""

from greencode.core.interfaces import EnergyEstimator, CarbonEstimator
from greencode.core.types import BenchmarkMetrics, EnergyEstimate, CarbonEstimate


class SCIEnergyEstimator(EnergyEstimator):
    """Defensible Energy Estimation using TDP-scaled hardware model.

    Distinguishes measured metrics (runtime, CPU, memory) from estimated energy consumption.
    """

    def __init__(
        self,
        cpu_tdp_watts: float = 45.0,  # Representative CPU Thermal Design Power (Watts)
        mem_power_watts_per_gb: float = 0.38,  # DDR4/DDR5 RAM estimate per GB
    ):
        self.cpu_tdp_watts = cpu_tdp_watts
        self.mem_power_watts_per_gb = mem_power_watts_per_gb

    def estimate_energy(self, metrics: BenchmarkMetrics) -> EnergyEstimate:
        time_seconds = metrics.median_time_ms / 1000.0

        # CPU load scaling
        cpu_usage_ratio = max(metrics.cpu_percent / 100.0, 0.05)  # min 5% idle
        cpu_power = self.cpu_tdp_watts * cpu_usage_ratio

        # RAM power scaling
        mem_gb = metrics.peak_memory_mb / 1024.0
        mem_power = mem_gb * self.mem_power_watts_per_gb

        total_power_watts = cpu_power + mem_power
        energy_joules = total_power_watts * time_seconds
        energy_kwh = energy_joules / 3.6e6

        return EnergyEstimate(
            energy_joules=energy_joules,
            energy_kwh=energy_kwh,
            is_estimated=True,
            methodology=f"SCI TDP Model (CPU {self.cpu_tdp_watts}W @ {metrics.cpu_percent:.1f}% load + RAM {metrics.peak_memory_mb:.1f}MB)",
        )


class OperationalCarbonEstimator(CarbonEstimator):
    """Operational Carbon Estimator based on energy estimates and grid carbon intensity."""

    def estimate_carbon(
        self,
        energy: EnergyEstimate,
        location_grid_intensity: float = 475.0,  # gCO2eq/kWh global grid average
    ) -> CarbonEstimate:
        carbon_g = energy.energy_kwh * location_grid_intensity
        return CarbonEstimate(
            carbon_g_co2=carbon_g,
            grid_intensity_g_kwh=location_grid_intensity,
            is_estimated=True,
        )
