"""
Standard Grid Carbon Intensity Registry with complete provenance metadata.

Ensures that every carbon intensity factor used within GreenCode AI carries
verifiable provenance (source publication/database, geographic region,
applicable time period, and explicit CO2 vs CO2e accounting metric).
Strictly prohibits undocumented universal values.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from services.analysis.schemas import CarbonIntensityConfig, CarbonIntensityProvenance

GRID_INTENSITY_PRESETS: Dict[str, CarbonIntensityConfig] = {
    "US_EPA_EGRID_2022": CarbonIntensityConfig(
        intensity_g_per_kwh=373.35,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022 (released Jan 2024)",
            region="US (National Average)",
            applicable_period="2022",
            metric="CO2",
            description=(
                "US national annual average net generation total output emission rate "
                "(823.1 lb CO2/MWh = 373.35 gCO2/kWh). Note: generation-based factor, "
                "excludes transmission and distribution grid losses."
            ),
        ),
    ),
    "US_CA_CAMX_EPA_2022": CarbonIntensityConfig(
        intensity_g_per_kwh=225.62,
        provenance=CarbonIntensityProvenance(
            source="EPA eGRID 2022 (released Jan 2024)",
            region="CAMX (WECC California)",
            applicable_period="2022",
            metric="CO2",
            description=(
                "California eGRID subregion CAMX annual average net generation total output emission rate "
                "(497.4 lb CO2/MWh = 225.62 gCO2/kWh). Note: generation-based factor, "
                "excludes transmission and distribution grid losses."
            ),
        ),
    ),
    "FR_RTE_2023": CarbonIntensityConfig(
        intensity_g_per_kwh=32.4,
        provenance=CarbonIntensityProvenance(
            source="RTE France Bilan Électrique 2023",
            region="FR",
            applicable_period="2023",
            metric="CO2e",
            description=(
                "France direct electricity production greenhouse gas emission factor from "
                "RTE 2023 Annual Electricity Review (32.4 gCO2e/kWh)."
            ),
        ),
    ),
    "DE_UBA_2023": CarbonIntensityConfig(
        intensity_g_per_kwh=380.0,
        provenance=CarbonIntensityProvenance(
            source="German Environment Agency (Umweltbundesamt / UBA) 2023",
            region="DE",
            applicable_period="2023",
            metric="CO2",
            description=(
                "German electricity grid mix direct CO2 emission factor from German Environment "
                "Agency (Umweltbundesamt / UBA 2023, direct CO2 emissions per kWh)."
            ),
        ),
    ),
    "UK_DESNZ_2023": CarbonIntensityConfig(
        intensity_g_per_kwh=177.00,
        provenance=CarbonIntensityProvenance(
            source="UK DESNZ Greenhouse Gas Conversion Factors 2023",
            region="GB",
            applicable_period="2023",
            metric="CO2e",
            description=(
                "UK Government greenhouse gas reporting conversion factors for UK grid electricity "
                "generation including imports (0.17700 kgCO2e/kWh = 177.00 gCO2e/kWh). "
                "Note: generation factor, excludes transmission and distribution grid losses."
            ),
        ),
    ),
    "IN_CEA_2023": CarbonIntensityConfig(
        intensity_g_per_kwh=716.0,
        provenance=CarbonIntensityProvenance(
            source="Central Electricity Authority (CEA) India CO2 Baseline Database v19 (Dec 2023)",
            region="IN",
            applicable_period="2022-2023",
            metric="CO2",
            description=(
                "India national grid weighted average net generation CO2 emission factor including "
                "RES (0.716 tCO2/MWh = 716.0 gCO2/kWh). Note: generation-based factor from Central "
                "Electricity Authority baseline database."
            ),
        ),
    ),
}

_PRESET_ALIASES: Dict[str, str] = {
    "US": "US_EPA_EGRID_2022",
    "USA": "US_EPA_EGRID_2022",
    "US_CA": "US_CA_CAMX_EPA_2022",
    "US-CA": "US_CA_CAMX_EPA_2022",
    "CA": "US_CA_CAMX_EPA_2022",
    "CAMX": "US_CA_CAMX_EPA_2022",
    "FR": "FR_RTE_2023",
    "FRANCE": "FR_RTE_2023",
    "DE": "DE_UBA_2023",
    "GERMANY": "DE_UBA_2023",
    "UK": "UK_DESNZ_2023",
    "GB": "UK_DESNZ_2023",
    "IN": "IN_CEA_2023",
    "INDIA": "IN_CEA_2023",
}


def get_grid_intensity_preset(preset_name: str) -> Optional[CarbonIntensityConfig]:
    """
    Looks up a grid carbon intensity preset by key or alias (case-insensitive).
    Returns None if preset is not found.
    """
    if not preset_name or not preset_name.strip():
        return None
    norm = preset_name.strip().upper().replace("-", "_")
    if norm in GRID_INTENSITY_PRESETS:
        return GRID_INTENSITY_PRESETS[norm]
    alias_key = _PRESET_ALIASES.get(norm)
    if alias_key and alias_key in GRID_INTENSITY_PRESETS:
        return GRID_INTENSITY_PRESETS[alias_key]
    return None


def list_grid_presets() -> List[str]:
    """Returns list of available preset identifiers."""
    return list(GRID_INTENSITY_PRESETS.keys())
