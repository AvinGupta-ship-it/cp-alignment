"""Regional health damages per ton from reduced-complexity models (Component M).

Three published sources of marginal damages enter the ensemble. Each keeps its native
concentration-response function, value of a statistical life (VSL), dollar year and pathway
coverage; ``harmonize`` adds a variant on a common VSL and dollar year.

- EASIUR (Heo, Adams and Gao 2016): county marginal social costs for ground-level area sources
  and 150 m and 300 m stacks, annual and by season; PM2.5 pathways (primary elemental carbon,
  SO2, NOx, NH3); VSL $8.8 million (2010 USD), relative risk 1.06 per 10 µg/m³ (Krewski et al.
  2009); 2005 population and income.
- InMAP source-receptor matrix marginal values (Goodkind et al. 2019): marginal damages by
  source grid cell and release layer (ground, low stack, high stack); PM2.5 pathways (primary
  PM2.5, SO2, NOx, NH3, VOC); 2011 USD. The VSL implied by the published damage and mortality
  columns is computed by ``inmap_implied_vsl``.
- EPA sector benefit-per-ton estimates (U.S. EPA 2024): state-level values for stationary
  internal combustion engines in 2025, 2019 USD, VSL $11.3 million (2019 USD, 2025 income), PM2.5
  pathways under two long-term mortality functions ("low" and "high") and ozone pathways for NOx
  and VOC under short-term and long-term mortality functions.

Emission factors per kWh of engine output come from the Tier 2 ceiling for engines above 560 kW
(40 CFR part 1039 appendix I) split with AP-42 section 3.4 ratios, or from AP-42 uncontrolled
factors for engines built before Tier 2.
"""

from __future__ import annotations

import io
import math
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

__all__ = [
    "EASIUR_VALUATION",
    "EPA_BPT_VALUATION",
    "EPA_VARIANTS",
    "EmissionScenario",
    "SEASONS",
    "SiteDamages",
    "Valuation",
    "ap42_uncontrolled",
    "easiur_site",
    "epa_site",
    "harmonize",
    "inmap_cell",
    "inmap_implied_vsl",
    "inmap_site",
    "inmap_valuation",
    "inmap_xy",
    "native",
    "read_cpi",
    "read_easiur_county",
    "read_epa_bpt",
    "read_inmap_cells",
    "season_of",
    "tier2_ceiling",
    "to_dollar_year",
]

POLLUTANTS = ("nox", "pm25", "so2", "voc")
LB_PER_HP_HR_TO_G_PER_KWH = 608.0  # AP-42 Table 3.4-1 note a: 0.608 kg/kWh per lb/hp-hr

# AP-42 Table 3.4-1 (large stationary diesel, uncontrolled), lb/hp-hr.
AP42_NOX = 0.024
AP42_TOC = 7.05e-4
AP42_NONMETHANE_SHARE = 0.91
AP42_SOX_PER_PCT_S = 8.09e-3
# AP-42 Table 3.4-2, total PM-10 0.0573 lb/MMBtu at the AP-42 average BSFC of 7,000 Btu/hp-hr.
AP42_PM10_LB_PER_MMBTU = 0.0573
AP42_BSFC_BTU_PER_HP_HR = 7000.0
SHORT_TONS_PER_METRIC_TON = 1000.0 / 907.18474
ULSD_SULFUR_PCT = 0.0015  # 15 ppm sulfur diesel required by 40 CFR 60.4207(b)


@dataclass(frozen=True)
class EmissionScenario:
    """Emission rates in g per kWh of engine output (equal to kg per MWh)."""

    name: str
    g_per_kwh: dict[str, float]
    basis: str


def _so2_ulsd() -> float:
    return AP42_SOX_PER_PCT_S * ULSD_SULFUR_PCT * LB_PER_HP_HR_TO_G_PER_KWH


def tier2_ceiling(nox_nmhc: float = 6.4, pm: float = 0.20) -> EmissionScenario:
    """Tier 2 ceiling, NOx+NMHC split in the AP-42 ratio of NOx to nonmethane hydrocarbons.

    All particulate matter is treated as PM2.5, an upper bound for diesel exhaust.
    """
    nmhc = AP42_TOC * AP42_NONMETHANE_SHARE
    nox_share = AP42_NOX / (AP42_NOX + nmhc)
    return EmissionScenario(
        "tier2_ceiling",
        {
            "nox": nox_nmhc * nox_share,
            "voc": nox_nmhc * (1.0 - nox_share),
            "pm25": pm,
            "so2": _so2_ulsd(),
        },
        "40 CFR 1039 appendix I (kW > 560): NOx+NMHC 6.4, PM 0.20 g/kWh; NOx/NMHC split and SO2 "
        "from AP-42 Table 3.4-1 with 15 ppm sulfur fuel",
    )


def ap42_uncontrolled() -> EmissionScenario:
    """AP-42 uncontrolled factors for large diesel engines (engines built before Tier 2)."""
    pm10_lb_per_hp_hr = AP42_PM10_LB_PER_MMBTU * AP42_BSFC_BTU_PER_HP_HR / 1e6
    return EmissionScenario(
        "ap42_uncontrolled",
        {
            "nox": AP42_NOX * LB_PER_HP_HR_TO_G_PER_KWH,
            "voc": AP42_TOC * AP42_NONMETHANE_SHARE * LB_PER_HP_HR_TO_G_PER_KWH,
            "pm25": pm10_lb_per_hp_hr * LB_PER_HP_HR_TO_G_PER_KWH,
            "so2": _so2_ulsd(),
        },
        "AP-42 Tables 3.4-1 and 3.4-2, uncontrolled; PM-10 treated as PM2.5; 15 ppm sulfur fuel",
    )


@dataclass(frozen=True)
class Valuation:
    model: str
    dollar_year: int
    vsl_musd: float
    vsl_dollar_year: int
    mortality: str
    pathways: tuple[str, ...]
    notes: str = ""


@dataclass(frozen=True)
class SiteDamages:
    """Marginal damages in $ per metric ton by pollutant for one site, variant and season."""

    valuation: Valuation
    variant: str
    season: str
    usd_per_t: dict[str, float] = field(default_factory=dict)

    def per_mwh(self, scenario: EmissionScenario) -> float:
        """Damages in the valuation's dollars per MWh of engine output (kg/MWh times $/t)."""
        return sum(scenario.g_per_kwh.get(p, 0.0) * v / 1000.0 for p, v in self.usd_per_t.items())


EASIUR_VALUATION = Valuation(
    "EASIUR",
    2010,
    8.8,
    2010,
    "Krewski et al. (2009), relative risk 1.06 per 10 µg/m³",
    ("pm25_primary", "pm25_from_so2", "pm25_from_nox", "pm25_from_nh3"),
    "county values; 2005 population and income; primary PM2.5 represented by elemental carbon",
)
EPA_BPT_VALUATION = Valuation(
    "EPA-BPT-ICE",
    2019,
    11.3,
    2019,
    "PM2.5: long-term exposure, low and high functions; ozone: short-term and long-term",
    ("pm25_primary", "pm25_from_so2", "pm25_from_nox", "ozone_from_nox", "ozone_from_voc"),
    "state-level values for internal combustion engines, analysis year 2025, 2% discount rate",
)

SEASONS = ("Winter", "Spring", "Summer", "Fall")


def season_of(month: int) -> str:
    """EASIUR seasons: winter December–February, spring March–May, summer June–August."""
    return SEASONS[(month % 12) // 3]


def read_easiur_county(zip_path: Path) -> pd.DataFrame:
    """EASIUR county marginal social costs from the archive, indexed by five-digit FIPS."""
    member = (
        "EASIUR_input/EASIUR-POP2005-INC2005-USD2010-V20160122-County-XLSX/"
        "Marginal-Social-Cost.xlsx"
    )
    with zipfile.ZipFile(zip_path) as zf:
        raw = zf.read(member)
    table = pd.read_excel(io.BytesIO(raw), engine="calamine")
    table = table.rename(columns={table.columns[0]: "fips"})
    table = table[pd.to_numeric(table["fips"], errors="coerce").notna()].copy()
    table["fips"] = table["fips"].astype(int).map(lambda v: f"{v:05d}")
    return table.set_index("fips").astype(float)


EASIUR_SPECIES = {"pm25": "PEC", "so2": "SO2", "nox": "NOX"}


def easiur_site(table: pd.DataFrame, fips: str, season: str, release: str = "Area") -> SiteDamages:
    """EASIUR damages at a county for ``season`` ("Annual" or a season) and release class."""
    row = table.loc[fips]
    usd = {p: float(row[f"{s} {season} {release}"]) for p, s in EASIUR_SPECIES.items()}
    return SiteDamages(EASIUR_VALUATION, release, season, usd)


# InMAP grid: Lambert conformal conic on a sphere (InMAP_shape_prj.txt in the archive).
_R = 6370997.0
_PHI1, _PHI2, _PHI0, _LAM0 = (math.radians(v) for v in (33.0, 45.0, 40.0, -97.0))
_N = math.log(math.cos(_PHI1) / math.cos(_PHI2)) / math.log(
    math.tan(math.pi / 4 + _PHI2 / 2) / math.tan(math.pi / 4 + _PHI1 / 2)
)
_F = math.cos(_PHI1) * math.tan(math.pi / 4 + _PHI1 / 2) ** _N / _N
_RHO0 = _R * _F / math.tan(math.pi / 4 + _PHI0 / 2) ** _N


def inmap_xy(lat: float, lon: float) -> tuple[float, float]:
    """Project geographic coordinates to the InMAP grid (meters)."""
    rho = _R * _F / math.tan(math.pi / 4 + math.radians(lat) / 2) ** _N
    theta = _N * (math.radians(lon) - _LAM0)
    return rho * math.sin(theta), _RHO0 - rho * math.cos(theta)


def read_inmap_cells(zip_path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path) as zf:
        raw = zf.read("marginal_values_updated_110819.csv")
    return pd.read_csv(io.BytesIO(raw))


def inmap_cell(cells: pd.DataFrame, lat: float, lon: float) -> pd.Series:
    """The InMAP cell containing a location (half-open on the north and east edges)."""
    x, y = inmap_xy(lat, lon)
    hit = cells[
        (cells["Location_W"] <= x)
        & (x < cells["Location_E"])
        & (cells["Location_S"] <= y)
        & (y < cells["Location_N"])
    ]
    if len(hit) != 1:
        raise LookupError(f"{len(hit)} InMAP cells contain ({lat}, {lon})")
    return hit.iloc[0]


INMAP_SPECIES = {"pm25": "PM2.5", "so2": "SO2", "nox": "NOx", "voc": "VOC"}


def inmap_implied_vsl(cells: pd.DataFrame) -> float:
    """VSL (million 2011 USD) implied by the published damage and mortality columns."""
    md, mm = cells["MD_PM2.5_ground"], cells["MM_PM2.5_ground"]
    ok = mm > 0
    return float(np.median(md[ok] / mm[ok]) / 1e6)


def inmap_valuation(cells: pd.DataFrame) -> Valuation:
    return Valuation(
        "InMAP-ISRM",
        2011,
        round(inmap_implied_vsl(cells), 3),
        2011,
        "as published with the ISRM marginal values (Goodkind et al. 2019)",
        ("pm25_primary", "pm25_from_so2", "pm25_from_nox", "pm25_from_voc", "pm25_from_nh3"),
        "grid-cell values; annual",
    )


def inmap_site(cells: pd.DataFrame, lat: float, lon: float, layer: str = "ground") -> SiteDamages:
    row = inmap_cell(cells, lat, lon)
    usd = {p: float(row[f"MD_{s}_{layer}"]) for p, s in INMAP_SPECIES.items()}
    return SiteDamages(inmap_valuation(cells), layer, "Annual", usd)


def read_epa_bpt(
    pm_xlsx: Path, o3_xlsx: Path, state: str = "TX", discount: int = 2
) -> dict[str, dict[str, float]]:
    """EPA benefit-per-ton values for internal combustion engines in one state, by pathway.

    EPA divides benefits by emissions from its inventories, which are kept in short tons; the
    values are converted here to dollars per metric ton like the other models.
    """
    out: dict[str, dict[str, float]] = {}
    for level in ("low", "high"):
        d = pd.read_excel(pm_xlsx, sheet_name=f"ICE_{level}_{discount}", engine="calamine")
        row = d[d["State"] == state].iloc[0]
        out[f"pm_{level}"] = {
            "pm25": float(row["PM"]) * SHORT_TONS_PER_METRIC_TON,
            "so2": float(row["SO2"]) * SHORT_TONS_PER_METRIC_TON,
            "nox": float(row["NOX"]) * SHORT_TONS_PER_METRIC_TON,
        }
    for term in ("short", "long"):
        d = pd.read_excel(o3_xlsx, sheet_name=f"ICE_{term}_{discount}", engine="calamine")
        row = d[d["State"] == state].iloc[0]
        out[f"o3_{term}"] = {
            "nox": float(row["NOX"]) * SHORT_TONS_PER_METRIC_TON,
            "voc": float(row["VOC"]) * SHORT_TONS_PER_METRIC_TON,
        }
    return out


EPA_VARIANTS = {
    "low": ("pm_low", "o3_short"),
    "central": ("pm_low", "o3_long"),
    "high": ("pm_high", "o3_long"),
}
"""Pairings: ``central`` is the pairing EPA tabulates in the technical support document."""


def epa_site(bpt: dict[str, dict[str, float]], variant: str = "central") -> SiteDamages:
    usd: dict[str, float] = {}
    for part in EPA_VARIANTS[variant]:
        for p, v in bpt[part].items():
            usd[p] = usd.get(p, 0.0) + v
    return SiteDamages(EPA_BPT_VALUATION, variant, "Annual", usd)


def read_cpi(csv_path: Path) -> pd.Series:
    """Annual average CPI-U (CUUR0000SA0) from monthly values, complete years only."""
    d = pd.read_csv(csv_path, parse_dates=["observation_date"])
    col = [c for c in d.columns if c != "observation_date"][0]
    d = d[pd.to_numeric(d[col], errors="coerce").notna()]
    by_year = d.groupby(d["observation_date"].dt.year)[col]
    counts = by_year.count()
    return by_year.mean().astype(float)[counts == 12]


def to_dollar_year(value: float, from_year: int, to_year: int, cpi: pd.Series) -> float:
    return value * float(cpi.loc[to_year]) / float(cpi.loc[from_year])


def harmonize(
    site: SiteDamages, cpi: pd.Series, to_year: int, vsl_musd: float, vsl_year: int
) -> SiteDamages:
    """Rescale to a common VSL and dollar year.

    Mortality dominates every model's damages, so the whole value is scaled by the ratio of
    VSLs in common dollars; morbidity is scaled with it, a stated approximation.
    """
    v = site.valuation
    native_vsl = to_dollar_year(v.vsl_musd, v.vsl_dollar_year, to_year, cpi)
    common_vsl = to_dollar_year(vsl_musd, vsl_year, to_year, cpi)
    factor = to_dollar_year(1.0, v.dollar_year, to_year, cpi) * common_vsl / native_vsl
    val = Valuation(
        v.model,
        to_year,
        common_vsl,
        to_year,
        v.mortality,
        v.pathways,
        f"harmonized from {v.dollar_year} USD and VSL {v.vsl_musd} million ({v.vsl_dollar_year})",
    )
    return SiteDamages(
        val, site.variant, site.season, {p: x * factor for p, x in site.usd_per_t.items()}
    )


def native(site: SiteDamages, cpi: pd.Series, to_year: int) -> SiteDamages:
    """Convert to ``to_year`` dollars by CPI only, keeping the native VSL."""
    v = site.valuation
    factor = to_dollar_year(1.0, v.dollar_year, to_year, cpi)
    val = Valuation(
        v.model,
        to_year,
        to_dollar_year(v.vsl_musd, v.vsl_dollar_year, to_year, cpi),
        to_year,
        v.mortality,
        v.pathways,
        f"native valuation, {v.dollar_year} USD",
    )
    return SiteDamages(
        val, site.variant, site.season, {p: x * factor for p, x in site.usd_per_t.items()}
    )
