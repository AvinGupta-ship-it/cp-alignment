"""Every number quoted in the extension manuscripts, computed from result files.

Writes ``paper/generated/values_txdc.tex`` (one ``\\V{key}`` macro per value) and
``paper/generated/value_sources_txdc.csv`` (key, value, source file, field), the
numerical-claim audit for manuscripts M3-M5 and the applied materials. A key used in a
manuscript but missing here stops the LaTeX build.

Usage: python studies/txdc/tables/values.py
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]


class Registry:
    def __init__(self) -> None:
        self.entries: dict[str, tuple[str, str, str]] = {}
        self._cache: dict[str, pd.DataFrame] = {}

    def table(self, rel: str, index_col: int | None = None) -> pd.DataFrame:
        key = f"{rel}|{index_col}"
        if key not in self._cache:
            self._cache[key] = pd.read_csv(ROOT / rel, index_col=index_col)
        return self._cache[key]

    def add(self, key: str, value: float | int | str, fmt: str, source: str, field: str) -> None:
        if key in self.entries:
            raise KeyError(f"duplicate value key {key}")
        text = value if isinstance(value, str) else format(value, fmt)
        if text.startswith("-"):
            text = "\\textminus{}" + text[1:]
        self.entries[key] = (text, source, field)

    def kv(self, key: str, rel: str, row: str, fmt: str, scale: float = 1.0) -> None:
        """A value from a two-column (name, value) result file."""
        v = self.table(rel, index_col=0).loc[row].iloc[0]
        try:
            num = float(v) * scale
        except (TypeError, ValueError):
            self.add(key, str(v), "", rel, row)
            return
        self.add(key, num, fmt, rel, row + (f" x {scale:g}" if scale != 1 else ""))

    def cell(
        self, key: str, rel: str, query: dict[str, object], col: str, fmt: str, scale: float = 1.0
    ) -> None:
        d = self.table(rel)
        for k, v in query.items():
            d = d[d[k] == v]
        if len(d) != 1:
            raise LookupError(f"{key}: {len(d)} rows in {rel} for {query}")
        val = float(d[col].iloc[0]) * scale
        desc = f"{col}[{', '.join(f'{k}={v}' for k, v in query.items())}]"
        self.add(key, val, fmt, rel, desc + (f" x {scale:g}" if scale != 1 else ""))


def build() -> Registry:  # noqa: PLR0915
    r = Registry()
    pct = 100.0
    # Census (E20, E21, E22)
    c = "results/e20/census_v0_summary.csv"
    for key, row in (
        ("censusRecords", "records"),
        ("censusFacilities", "facilities"),
        ("censusLocated", "facilities_located"),
        ("censusGeocoded", "records_geocoded_match"),
        ("censusGeocodeAttempted", "records_geocode_attempted"),
        ("censusOzoneSerious", "facilities_in_ozone_serious_areas"),
    ):
        r.kv(key, c, row, ".0f")
    h9 = "results/e21/h9_decision.csv"
    r.kv("hNineUnion", h9, "union_recall", ".2f")
    r.kv("hNineUnseen", h9, "unseen_fraction", ".2f")
    r.kv("hNineUnseenHi", h9, "unseen_fraction_hi95", ".2f")
    r.kv("hNineFacilities", h9, "facilities_v1", ".0f")
    r.kv("hNineDecision", h9, "decision", "")
    mse = r.table("results/e21/mse_v1.csv").sort_values("aic")
    best = mse.iloc[0]
    for key, col in (
        ("mseBestTotal", "total"),
        ("mseBestLo", "interval_low"),
        ("mseBestHi", "interval_high"),
    ):
        r.add(key, float(best[col]), ",.0f", "results/e21/mse_v1.csv", f"{col}, lowest AIC")
    ind = mse[mse["interactions"] == "none"].iloc[0]
    for key, col in (
        ("mseIndTotal", "total"),
        ("mseIndLo", "interval_low"),
        ("mseIndHi", "interval_high"),
    ):
        r.add(key, float(ind[col]), ",.0f", "results/e21/mse_v1.csv", f"{col}, independence")
    r.add("mseObserved", int(best["observed"]), "d", "results/e21/mse_v1.csv", "observed")
    cv = r.table("results/e20/census_v1_facilities.csv")
    r.add(
        "censusVOneLocated",
        int(cv["lat"].notna().sum()),
        "d",
        "results/e20/census_v1_facilities.csv",
        "lat notna",
    )
    r.add(
        "censusVOneRecords",
        int(cv["records"].sum()),
        "d",
        "results/e20/census_v1_facilities.csv",
        "sum records",
    )
    rec = "results/e21/recall_v1.csv"
    r.cell("recallTabs", rec, {"source": "tabs"}, "recall", ".2f")
    r.cell("recallTabsLo", rec, {"source": "tabs"}, "lo95", ".2f")
    r.cell("recallTabsHi", rec, {"source": "tabs"}, "hi95", ".2f")
    r.cell("recallTitleV", rec, {"source": "tceq_title_v"}, "recall", ".2f")
    tv = r.table("results/e22/title_v_data_centers.csv")
    src = "results/e22/title_v_data_centers.csv"
    r.add("titleVPermits", len(tv), "d", src, "rows (distinct permits)")
    r.add("titleVWithCount", int(tv["generators"].notna().sum()), "d", src, "generators notna")
    r.add("titleVGenerators", int(tv["generators"].sum()), ",d", src, "sum generators")
    r.add(
        "titleVFloorGW",
        float(tv["backup_mw_floor"].sum()) / 1000,
        ".2f",
        src,
        "sum backup_mw_floor / 1000",
    )
    r.add(
        "titleVLinked", int(tv["census_facility"].notna().sum()), "d", src, "census_facility notna"
    )
    r.add("titleVBexar", int((tv["county"] == "Bexar").sum()), "d", src, "county == Bexar")
    # Substitution (E24)
    s9 = "results/e24/share_sigma_ge_0p9_by_duration_and_share.csv"
    t = r.table(s9).set_index("duration_h")
    r.add("sigmaShareHalfHourHalf", float(t.loc[0.5, "0.5"]), ".2f", s9, "duration 0.5, share 0.5")
    r.add("sigmaShareOneHourHalf", float(t.loc[1.0, "0.5"]), ".2f", s9, "duration 1, share 0.5")
    r.add("sigmaShareOneHourFull", float(t.loc[1.0, "1.0"]), ".2f", s9, "duration 1, share 1")
    r.add("sigmaShareTwoHourHalf", float(t.loc[2.0, "0.5"]), ".2f", s9, "duration 2, share 0.5")
    md = "results/e24/median_sigma_by_duration_and_share.csv"
    t = r.table(md).set_index("duration_h")
    r.add("sigmaMedOneHourHalf", float(t.loc[1.0, "0.5"]), ".2f", md, "duration 1, share 0.5")
    r.add(
        "sigmaMedQuarterQuarter", float(t.loc[0.25, "0.25"]), ".2f", md, "duration 0.25, share 0.25"
    )
    r.kv(
        "thermalShareP95",
        "results/e24/h11_decision.csv",
        "p95_thermal_share_of_demand_at_0p5h",
        ".0f",
        pct,
    )
    r.kv("twinCampuses", "results/e24/h11_decision.csv", "campuses", ".0f")
    # Event catalog (E25)
    ep = r.table("results/e25/episodes.csv")
    r.add("episodes", len(ep), "d", "results/e25/episodes.csv", "rows")
    r.add(
        "episodesImplied",
        int((ep["implied_level"] >= 1).sum()),
        "d",
        "results/e25/episodes.csv",
        "implied_level >= 1",
    )
    r.add(
        "episodesUnderHour",
        float((ep["duration_h"] < 1.0).mean()) * pct,
        ".0f",
        "results/e25/episodes.csv",
        "share duration_h < 1 x 100",
    )
    an = r.table("results/e25/annual_summary.csv").set_index("year")
    for y in (2016, 2022, 2023):
        r.add(
            f"hoursWatch{y}",
            float(an.loc[y, "hours_below_watch"]),
            ".0f" if y != 2023 else ".1f",
            "results/e25/annual_summary.csv",
            f"hours_below_watch[{y}]",
        )
    sh = r.table("results/e25/uri_load_shed_hourly.csv")
    r.add(
        "uriShedTWh",
        float(sh["load_shed_mw_mean"].sum()) / 1e6,
        ".2f",
        "results/e25/uri_load_shed_hourly.csv",
        "sum hourly mean MW / 1e6",
    )
    r.add(
        "uriShedMax",
        float(sh["load_shed_mw_mean"].max()),
        ",.0f",
        "results/e25/uri_load_shed_hourly.csv",
        "max hourly mean MW",
    )
    # Damages (E27)
    sm = "results/e27/damages_per_mwh_summary.csv"
    for key, model in (("Easiur", "EASIUR"), ("Inmap", "InMAP-ISRM"), ("Epa", "EPA-BPT-ICE")):
        r.cell(f"dmg{key}Med", sm, {"model": model, "valuation": "native"}, "50%", ",.0f")
        r.cell(f"dmg{key}Lo", sm, {"model": model, "valuation": "native"}, "5%", ",.0f")
        r.cell(f"dmg{key}Hi", sm, {"model": model, "valuation": "native"}, "95%", ",.0f")
    a = "results/e27/h12a_native.csv"
    r.cell("hTwelveAMaxRatio", a, {"model": "InMAP-ISRM"}, "max_ratio_to_voll", ".3f")
    r.cell("hTwelveABreakEven", a, {"model": "InMAP-ISRM"}, "break_even_voll_for_0p1", ",.0f")
    b = "results/e27/h12b_native.csv"
    for key, model in (("Easiur", "EASIUR"), ("Inmap", "InMAP-ISRM"), ("Epa", "EPA-BPT-ICE")):
        r.cell(f"hTwelveB{key}", b, {"model": model}, "share_site_intervals_damage_gt_price", ".2f")
    r.cell("preEeaPriceMed", b, {"model": "EASIUR"}, "median_price_2024", ".0f")
    r.cell("preEeaIntervals", b, {"model": "EASIUR"}, "intervals", ",.0f")
    se = r.table("results/e27/easiur_seasonal_by_site.csv")
    na = se[se["ozone_area"].notna()]
    r.add(
        "summerWinterMed",
        float(na["summer_to_winter"].median()),
        ".2f",
        "results/e27/easiur_seasonal_by_site.csv",
        "median summer_to_winter, ozone areas",
    )
    r.add(
        "summerWinterMax",
        float(na["summer_to_winter"].max()),
        ".2f",
        "results/e27/easiur_seasonal_by_site.csv",
        "max summer_to_winter, ozone areas",
    )
    val = "results/e27/validation.csv"
    r.kv("inmapVsl", val, "inmap_implied_vsl_musd_2011", ".2f")
    r.kv("inmapCentroidInside", val, "published_centroid_inside_share", ".0f", pct)
    r.kv("inmapCentroidRms", val, "published_centroid_offset_rms_km", ".1f")
    # Replay and rules (E26, E31)
    h15 = "results/e31/h15_decision.csv"
    for key, model in (("Easiur", "EASIUR"), ("Inmap", "InMAP-ISRM"), ("Epa", "EPA-BPT-ICE")):
        for fleet in ("2GW", "71GW"):
            r.cell(
                f"red{key}{fleet.replace('GW', '')}",
                h15,
                {"fleet": fleet, "model": model},
                "median_reduction",
                ".0f",
                pct,
            )
        r.cell(
            f"redTech{key}",
            h15,
            {"fleet": "71GW", "model": model},
            "median_reduction_cleanest_tech",
            ".0f",
            pct,
        )
    uri = "results/e26/uri_replay_summary.csv"
    r.cell(
        "uriAvoided20",
        uri,
        {"fleet": "20GW", "model": "EASIUR", "rule": "pro_rata"},
        "avoided_shed_mwh_mean",
        ".0f",
        1e-3,
    )
    r.cell(
        "uriAvoided20Share",
        uri,
        {"fleet": "20GW", "model": "EASIUR", "rule": "pro_rata"},
        "avoided_shed_mwh_mean",
        ".0f",
        pct / 999791.6666666666,
    )
    for key, model in (("Easiur", "EASIUR"), ("Inmap", "InMAP-ISRM"), ("Epa", "EPA-BPT-ICE")):
        r.cell(
            f"uriDpm{key}Pr",
            uri,
            {"fleet": "71GW", "model": model, "rule": "pro_rata"},
            "damages_per_avoided_mwh",
            ",.0f",
        )
        r.cell(
            f"uriDpm{key}Dw",
            uri,
            {"fleet": "71GW", "model": model, "rule": "damage_weighted"},
            "damages_per_avoided_mwh",
            ",.0f",
        )
    # Near field (E28)
    r.kv("screenMin", "results/e28/summary.csv", "min_max_no2_ug_m3", ",.0f")
    aer = ROOT / "results/e28/aermod_summary.csv"
    if aer.exists():
        s = "results/e28/aermod_summary.csv"
        for site in ("DFW", "SAT"):
            for cfg in ("primary", "stack_6m", "half_load", "urban"):
                for fence in (30.0, 75.0, 150.0):
                    key = f"aer{site.title()}{cfg.title().replace('_', '')}{int(fence)}"
                    r.cell(
                        key,
                        s,
                        {"config": cfg, "site": site, "fence_m": fence},
                        "share_above",
                        ".0f",
                        pct,
                    )
            r.cell(
                f"aerHours{site.title()}",
                s,
                {"config": "primary", "site": site, "fence_m": 75.0},
                "event_hours",
                ",.0f",
            )
        r.kv("hThirteenDecision", "results/e28/h13_decision_aermod.csv", "decision", "")
        sm = "results/e28/aermod_share_modelable_hours.csv"
        for site in ("DFW", "SAT"):
            r.cell(
                f"aerModelable{site.title()}",
                sm,
                {"config": "primary", "site": site, "fence_m": 75.0},
                "share_above_modelable",
                ".0f",
                pct,
            )
        cm = r.table("results/e28/aermod_calm_missing_by_year.csv").groupby("site").sum()
        for site in ("DFW", "SAT"):
            r.add(
                f"aerCalm{site.title()}",
                int(cm.loc[site, "calm_or_missing"]),
                "d",
                "results/e28/aermod_calm_missing_by_year.csv",
                f"sum calm_or_missing, {site}",
            )
        rq = "results/e28/aermod_ring_quantiles.csv"
        for site in ("DFW", "SAT"):
            for ring in (300.0, 600.0, 1000.0):
                r.cell(
                    f"aerRing{site.title()}{int(ring)}",
                    rq,
                    {"config": "primary", "site": site, "ring_m": ring},
                    "share_above",
                    ".0f",
                    pct,
                )
            r.cell(
                f"aerMedian{site.title()}75",
                rq,
                {"config": "primary", "site": site, "ring_m": 75.0},
                "median_ug_m3",
                ",.0f",
            )
    # Co-location (E29, E30)
    h14 = "results/e29/h14_decision.csv"
    r.kv("fAll", h14, "coverage_all_windows", ".0f", pct)
    r.kv("fShoulder", h14, "coverage_shoulder_months", ".0f", pct)
    r.kv("fSummer", h14, "coverage_summer_months", ".0f", pct)
    r.kv("fWindows", h14, "windows", ".0f")
    cs = "results/e30/cost_shift_by_pipeline.csv"
    for basis, k in (("posted_2026", "Posted"), ("revenue_neutral_12cp", "Neutral")):
        r.cell(
            f"shift400{k}",
            cs,
            {"pipeline_gw": 0.4, "rate_basis": basis},
            "cost_shift_musd_per_yr",
            ".1f",
        )
        r.cell(
            f"shiftGW{k}",
            cs,
            {"pipeline_gw": 1.0, "rate_basis": basis},
            "cost_shift_musd_per_yr",
            ".1f",
        )
        r.cell(
            f"rateGW{k}", cs, {"pipeline_gw": 1.0, "rate_basis": basis}, "rate_increase_pct", ".2f"
        )
        r.cell(
            f"rateTen{k}",
            cs,
            {"pipeline_gw": 10.0, "rate_basis": basis},
            "rate_increase_pct",
            ".1f",
        )
    inp = "results/e30/inputs.csv"
    r.kv("rateNeutral", inp, "rate_revenue_neutral_12cp_2026", ".2f")
    r.kv("ercotFourCp", inp, "ercot_4cp_2026_mw", ",.0f")
    r.kv("ercotTwelveCp", inp, "ercot_12cp_2026_mw", ",.0f")
    fm = r.table("results/e30/netting_share_by_month.csv").set_index("month")
    r.add(
        "fNov",
        float(fm.loc[11, "f_m_400mw"]) * pct,
        ".0f",
        "results/e30/netting_share_by_month.csv",
        "f_m_400mw[11] x 100",
    )
    rc = r.table("results/e29/eia923_reconciliation.csv")
    for m_, k in ((8, "Aug"), (4, "Apr")):
        r.add(
            f"recon{k}",
            float(rc.loc[rc["month"] == m_, "relative_difference"].iloc[0]) * pct,
            "+.2f",
            "results/e29/eia923_reconciliation.csv",
            f"relative_difference[{m_}] x 100",
        )
    # Self-generation (E32)
    sg = "results/e32/selfgen_value_by_v.csv"
    for v, k in ((100.0, "Low"), (1000.0, "High")):
        for col, name in (
            ("ratio_12_to_4", "Ratio"),
            ("ratio_lo90", "RatioLo"),
            ("ratio_hi90", "RatioHi"),
        ):
            r.cell(f"sg{name}{k}", sg, {"v_usd_per_mwh": v}, col, ".2f")
        r.cell(f"sgHoursFour{k}", sg, {"v_usd_per_mwh": v}, "selfgen_hours_per_mw_yr_4cp", ".0f")
        r.cell(
            f"sgHoursTwelve{k}",
            sg,
            {"v_usd_per_mwh": v},
            "selfgen_hours_per_mw_yr_12cp",
            ".1f" if k == "High" else ".0f",
        )
        r.cell(f"sgNoxFour{k}", sg, {"v_usd_per_mwh": v}, "nox_t_per_gw_yr_4cp", ",.0f")
        r.cell(f"sgNoxTwelve{k}", sg, {"v_usd_per_mwh": v}, "nox_t_per_gw_yr_12cp", ",.0f")
        r.cell(f"sgValueFour{k}", sg, {"v_usd_per_mwh": v}, "value_per_mwh_4cp", ",.0f")
        r.cell(f"sgValueTwelve{k}", sg, {"v_usd_per_mwh": v}, "value_per_mwh_12cp", ",.0f")
    r.kv("hSixteenDecision", "results/e32/h16_decision.csv", "part2_decision", "")
    r.kv("hTenDecision", "results/e22/h10_decision.csv", "decision", "")
    # Reported emissions (E23)
    e23 = "results/e23/implied_runtime.csv"
    ir = r.table(e23)
    r.add("eTwentyThreeSites", int(ir["site"].nunique()), "d", e23, "distinct sites")
    r.add("eTwentyThreeRecords", len(ir), "d", e23, "rows")
    r.add("eTwentyThreeMaxNox", float(ir["nox_t"].max()), ".1f", e23, "max nox_t")
    r.add("eTwentyThreeMaxMwh", float(ir["mwh_at_tier2"].max()), ",.0f", e23, "max mwh_at_tier2")
    lk = ir.dropna(subset=["full_load_hours_upper"])
    r.add(
        "eTwentyThreeLinkedHours",
        float(lk["full_load_hours_upper"].max()),
        ".1f",
        e23,
        "max full_load_hours_upper where linked",
    )
    # Substitutes (E33)
    e33 = "results/e33/summary.csv"
    r.kv("escapeBatteryH", e33, "escape_battery_h_sigma1h_lt_0p7_in_90pct", ".2f")
    r.kv("sigmaOneHourBattery", e33, "median_sigma_1h_battery_1h", ".2f")
    r.kv("batteryCapex", e33, "capex_usd_per_kwh_2024", ".0f")
    ms = r.table("results/e33/median_sigma_by_battery.csv", index_col=0)
    r.add(
        "sigmaOneHourQuarterBattery",
        float(ms.loc[0.25, "1.0"]),
        ".2f",
        "results/e33/median_sigma_by_battery.csv",
        "battery_h 0.25, duration 1.0",
    )
    bc = "results/e33/battery_cost_per_avoided_engine_mwh.csv"
    for hrs, k in ((10.0, "Ten"), (160.0, "Max")):
        r.cell(
            f"batteryCost{k}",
            bc,
            {"battery_h": 0.25, "deployment_h_per_year": hrs},
            "gross_cost_usd_per_avoided_engine_mwh",
            ",.0f",
        )
    # Portability (E36)
    e36 = "results/e36/e36_decision.csv"
    r.kv("pjmPeaksMatched", e36, "peaks_matched", ".0f")
    r.kv("pjmDaysMatched", e36, "days_matched", ".0f")
    r.kv("pjmPeaksMatchedFed", e36, "peaks_matched_federal_calendar", ".0f")
    r.kv("pjmDaysMatchedFed", e36, "days_matched_federal_calendar", ".0f")
    r.kv("pjmPeaks", e36, "peaks_published", ".0f")
    r.kv("pjmMwDiff", e36, "median_abs_mw_difference_pct", ".1f")
    r.kv("eThirtySixDecision", e36, "decision", "")
    # Ablations (E34)
    rob = ROOT / "results/e34/robustness.csv"
    if rob.exists():
        rb = r.table("results/e34/robustness.csv", index_col=0)["robust"]
        r.add(
            "ablationsRobust",
            int(rb.astype(bool).sum()),
            "d",
            "results/e34/robustness.csv",
            "count robust",
        )
        r.add("ablationsTotal", len(rb), "d", "results/e34/robustness.csv", "rows")
        ab = "results/e34/ablations.csv"
        r.cell(
            "ablEasiurApH12b",
            ab,
            {"alternative": "all_ap42", "model": "EASIUR"},
            "h12b_share_damage_gt_price",
            ".3f",
        )
        for alt, k in (("stack_height", "Stack"), ("all_ap42", "Ap")):
            for mo, mk in (("EASIUR", "Easiur"), ("InMAP-ISRM", "Inmap")):
                r.cell(
                    f"abl{mk}{k}Red",
                    ab,
                    {"alternative": alt, "model": mo},
                    "h15_median_reduction",
                    ".0f",
                    pct,
                )
        r.cell(
            "ablTargetEpisodes",
            ab,
            {"alternative": "target_2500", "model": "EASIUR"},
            "episodes",
            ".0f",
        )
    return r


def write(r: Registry) -> None:
    out = ROOT / "paper" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    lines = [
        "% Generated by studies/txdc/tables/values.py from result files. Do not edit.",
        "\\makeatletter",
        "\\providecommand{\\V}[1]{\\@ifundefined{val@#1}{\\errmessage{Undefined value key #1}}"
        "{\\@nameuse{val@#1}}}",
    ]
    for key in sorted(r.entries):
        lines.append(f"\\@namedef{{val@{key}}}{{{r.entries[key][0]}}}")
    lines.append("\\makeatother")
    (out / "values_txdc.tex").write_text("\n".join(lines) + "\n")
    with (out / "value_sources_txdc.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "value", "source", "field"])
        for key in sorted(r.entries):
            w.writerow([key, *r.entries[key]])


if __name__ == "__main__":
    reg = build()
    write(reg)
    print(f"{len(reg.entries)} values")
