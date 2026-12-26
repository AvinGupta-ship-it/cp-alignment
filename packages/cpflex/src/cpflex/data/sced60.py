"""ERCOT 60-Day SCED Disclosure Reports (DS-34): unit-level generation by SCED interval.

ERCOT publishes, for each operating day, a zip whose ``60d_SCED_Gen_Resource_Data`` file gives
every generation resource's telemetered net output, high sustained limit (HSL), status and base
point at each SCED run (about every five minutes). The report is posted 60 days after the
operating day; the public MIS listing (report type 13052) gives a document identifier per day.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Iterable
from datetime import date, datetime, timedelta

import pandas as pd
import requests

__all__ = [
    "COLUMNS",
    "LIST_URL",
    "download",
    "operating_days_covered",
    "parse_listing",
    "resource_output",
    "window_mean",
]

REPORT_TYPE_ID = 13052
LIST_URL = f"https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId={REPORT_TYPE_ID}"
DOWNLOAD_URL = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId={doc_id}"
SOURCE_ID = "DS-34"
LAG_DAYS = 60
COLUMNS = {
    "SCED Time Stamp": "sced_time",
    "Repeated Hour Flag": "repeated_hour",
    "Resource Name": "resource",
    "HSL": "hsl_mw",
    "Telemetered Resource Status": "status",
    "Base Point": "base_point_mw",
    "Telemetered Net Output": "net_output_mw",
}


def parse_listing(listing_json: str) -> pd.DataFrame:
    """Document id, publish time and implied operating day for each listed report."""
    docs = json.loads(listing_json)["ListDocsByRptTypeRes"]["DocumentList"]
    rows = []
    for entry in docs:
        d = entry["Document"]
        published = datetime.fromisoformat(d["PublishDate"])
        rows.append(
            {
                "doc_id": d["DocID"],
                "published": published,
                "operating_day": published.date() - timedelta(days=LAG_DAYS),
                "constructed_name": d["ConstructedName"],
                "bytes": int(d.get("ContentSize") or 0),
            }
        )
    return pd.DataFrame(rows).sort_values("operating_day").reset_index(drop=True)


def resource_output(
    zip_bytes: bytes, resources: Iterable[str] = (), prefix: str | None = None
) -> pd.DataFrame:
    """Rows of the generation-resource file for the named resources (or a name prefix), typed."""
    wanted = set(resources)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        name = next(n for n in z.namelist() if "60d_SCED_Gen_Resource_Data" in n)
        frames = []
        with z.open(name) as handle:
            header = pd.read_csv(handle, nrows=0).columns
        actual = {c: COLUMNS[c.strip()] for c in header if c.strip() in COLUMNS}
        missing = set(COLUMNS.values()) - set(actual.values())
        if missing:
            raise ValueError(f"{name}: columns not found: {sorted(missing)}")
        with z.open(name) as handle:
            reader = pd.read_csv(handle, usecols=list(actual), dtype=str, chunksize=200_000)
            for chunk in reader:
                chunk = chunk.rename(columns=actual)
                keep = chunk["resource"].isin(wanted)
                if prefix is not None:
                    keep |= chunk["resource"].str.startswith(prefix, na=False)
                frames.append(chunk[keep])
    df = pd.concat(frames, ignore_index=True)
    df["sced_time"] = pd.to_datetime(df["sced_time"], format="%m/%d/%Y %H:%M:%S")
    for c in ("hsl_mw", "base_point_mw", "net_output_mw"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def window_mean(output: pd.DataFrame, start: datetime, minutes: int = 30) -> pd.Series:
    """Mean of each resource's telemetered output over SCED runs in [start, start + minutes).

    ``start`` is local prevailing time, matching the SCED time stamps. Runs flagged as the
    repeated hour on the fall-back day are excluded.
    """
    end = start + timedelta(minutes=minutes)
    sel = output[(output["sced_time"] >= start) & (output["sced_time"] < end)]
    sel = sel[sel["repeated_hour"].fillna("N") != "Y"]
    return sel.groupby("resource")["net_output_mw"].mean()


def download(doc_id: str, s: requests.Session | None = None) -> bytes:
    s = s or requests.Session()
    resp = s.get(DOWNLOAD_URL.format(doc_id=doc_id), timeout=900)
    resp.raise_for_status()
    return resp.content


def operating_days_covered(listing: pd.DataFrame) -> tuple[date, date]:
    return listing["operating_day"].min(), listing["operating_day"].max()
