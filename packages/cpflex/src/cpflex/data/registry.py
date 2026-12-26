"""Registry of public data and document sources.

Each entry corresponds to a source identifier in ``docs/specs/DATA_CONTRACTS.md``
(``DS-xx``) or ``docs/specs/REGULATORY_REGISTER.md`` (``R-xx``). A source declares
how its downloadable artifacts are resolved; resolution and download are performed
by :mod:`cpflex.data.acquire`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

__all__ = [
    "EIA930_SIX_MONTH",
    "ERCOT_MIS_DOWNLOAD",
    "ERCOT_MIS_LIST",
    "GHCNH_ACCESS",
    "GHCNH_STATIONS",
    "ISD_HISTORY",
    "SOURCES",
    "Source",
    "get",
]

Resolver = Literal["urls", "ercot_mis", "page_links", "eia930", "ghcnh"]

ERCOT_MIS_LIST = (
    "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId={report_type_id}"
)
ERCOT_MIS_DOWNLOAD = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId={doc_id}"
EIA930_SIX_MONTH = (
    "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_{year}_{half}.csv"
)
ISD_HISTORY = "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv"
GHCNH_STATIONS = (
    "https://www.ncei.noaa.gov/oa/global-historical-climatology-network/hourly/doc/"
    "ghcnh-station-list.csv"
)
GHCNH_ACCESS = (
    "https://www.ncei.noaa.gov/oa/global-historical-climatology-network/hourly/access/"
    "by-year/{year}/parquet/GHCNh_{station}_{year}.parquet"
)
PUCT_DOCUMENT = "https://interchange.puc.texas.gov/Documents/{name}"


@dataclass(frozen=True)
class Source:
    """A public source whose artifacts are acquired into ``data/raw/<key>/``."""

    source_id: str
    key: str
    description: str
    resolver: Resolver
    params: Mapping[str, Any] = field(default_factory=dict)


def _puct(names: list[str]) -> list[str]:
    return [PUCT_DOCUMENT.format(name=n) for n in names]


SOURCES: tuple[Source, ...] = (
    Source(
        "R-01",
        "regulatory/puct_58000_order",
        "PUCT Project No. 58000, order adopting amendments to 16 TAC 25.192-25.193 and new 25.252",
        "urls",
        {
            "urls": _puct(
                [
                    "58000_89_1711275.PDF",
                    "58000_89_1711276.PDF",
                    "58000_89_1711277.PDF",
                ]
            )
        },
    ),
    Source(
        "R-03",
        "regulatory/puct_58000_texreg",
        "PUCT Project No. 58000, Texas Register acknowledgment (effective date)",
        "urls",
        {"urls": _puct(["58000_90_1711369.PDF"])},
    ),
    Source(
        "R-04",
        "regulatory/puct_58000_memos",
        "PUCT Project No. 58000, staff memorandum and Chairman's memorandum",
        "urls",
        {"urls": _puct(["58000_87_1710772.PDF", "58000_88_1710828.PDF"])},
    ),
    Source(
        "R-06",
        "regulatory/puct_rules_pre2027",
        "16 TAC 25.192 and 25.193 as in force before the Project No. 58000 amendments",
        "urls",
        {
            "urls": [
                "https://ftp.puc.texas.gov/public/puct-info/agency/rulesnlaws/subrules/electric/25.192/25.192.pdf",
                "https://ftp.puc.texas.gov/public/puct-info/agency/rulesnlaws/subrules/electric/25.193/25.193.pdf",
            ]
        },
    ),
    Source(
        "R-15",
        "regulatory/ercot_protocols_section9",
        "ERCOT Nodal Protocols Section 9 (Settlement and Billing), including 9.17.1",
        "page_links",
        {
            "page": "https://www.ercot.com/mktrules/nprotocols/current",
            "pattern": r"/09-[0-9]+_Nodal\.docx",
        },
    ),
    Source(
        "DS-01",
        "ercot/4cp_archive",
        "ERCOT Four Coincident Peak Calculations, 1996-2020 archive",
        "urls",
        {
            "urls": [
                "https://www.ercot.com/files/docs/2022/01/13/1996-2020_FourCoincidentPeakCalculations.zip"
            ]
        },
    ),
    Source(
        "DS-02",
        "ercot/4cp_np9_83_m",
        "ERCOT data product NP9-83-M, Four Coincident Peak Calculations by DSP",
        "ercot_mis",
        {"report_type_id": 13037},
    ),
    Source(
        "DS-03",
        "puct/wholesale_transmission_matrices",
        "PUCT wholesale transmission matrices and orders (Dockets 54507, 56050, 57491, 59080)",
        "urls",
        {
            "urls": _puct(
                [
                    "54507_51_1279999.ZIP",
                    "54507_59_1294199.PDF",
                    "56050_56_1376811.ZIP",
                    "56050_60_1394389.PDF",
                    "57491_51_1481445.ZIP",
                    "57491_58_1505349.PDF",
                    "59080_50_1603607.ZIP",
                    "59080_88_1699841.PDF",
                ]
            )
        },
    ),
    Source(
        "DS-04",
        "ercot/native_load_hourly",
        "ERCOT Hourly Load Data Archives (native load by weather zone)",
        "page_links",
        {
            "page": "https://www.ercot.com/gridinfo/load/load_hist",
            "pattern": (
                r"/(?:[Nn]ative_[Ll]oad_\d{4}\.(?:zip|xls)"
                r"|\d{4}_ercot_hourly_load_data\.xls)"
            ),
        },
    ),
    Source(
        "DS-05",
        "ercot/fuel_mix",
        "ERCOT Fuel Mix Report (15-minute generation by fuel), current and previous years",
        "page_links",
        {
            "page": "https://www.ercot.com/gridinfo/generation",
            "pattern": r"/(?:IntGenbyFuel\d{4}\.xlsx|FuelMixReport_PreviousYears\.zip)",
        },
    ),
    Source(
        "DS-07",
        "ercot/rtm_spp_historical",
        "ERCOT NP6-785-ER, historical real-time settlement point prices for load zones and hubs",
        "ercot_mis",
        {"report_type_id": 13061},
    ),
    Source(
        "DS-08",
        "ercot/rt_price_adders_15min",
        "ERCOT NP6-793-ER, historical real-time reserve and reliability price adders by "
        "15-minute settlement interval",
        "ercot_mis",
        {"report_type_id": 13240},
    ),
    Source(
        "DS-14",
        "ercot/dam_spp_historical",
        "ERCOT NP4-180-ER, historical day-ahead settlement point prices for load zones and hubs",
        "ercot_mis",
        {"report_type_id": 13060},
    ),
    Source(
        "DS-12",
        "eia/eia930_balance",
        "EIA-930 balancing authority six-month files (demand, demand forecast, generation)",
        "eia930",
        {"first_year": 2015, "last_year": 2026},
    ),
    Source(
        "DS-11",
        "noaa/ghcnh",
        "NOAA GHCN-hourly station observations for ERCOT weather-zone stations",
        "ghcnh",
        {
            "icao": [
                "KIAH",
                "KTYR",
                "KMAF",
                "KSPS",
                "KDFW",
                "KCRP",
                "KAUS",
                "KSAT",
                "KABI",
                "KBRO",
            ],
            "first_year": 2010,
            "last_year": 2026,
        },
    ),
)


def get(source_id: str) -> Source:
    """Return the registered source with the given identifier."""
    for source in SOURCES:
        if source.source_id == source_id:
            return source
    raise KeyError(f"unknown source identifier: {source_id}")
