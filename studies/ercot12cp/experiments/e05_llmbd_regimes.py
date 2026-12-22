"""E05: LLMBD regime analysis on archetype facility profiles.

For a grid of facility profiles (weather zone, PUE, cooling temperature sensitivity, idle
share, utilization pattern) over the 12CP periods ending 2016-2026, computes:

- the 12CP determinant at the counterfactual system windows of E02 and the facility's NCP at
  15-minute, rolling 30-minute, clock 30-minute and hourly resolution (P2 check and omega);
- the binding LLMBD term for kappa = NCP / CPD between 0.6 and 1.0;
- the curtailed energy needed to cap the facility's own NCP by x and the break-even value of
  compute R x / E(x); W250 is the NCP reduction (share of CPD) with break-even >= USD 250/MWh
  inside the slice where capping still lowers the LLMBD (NCP down to 0.85 CPD; a cap also
  lowers the 12CP demand);
- d(billing demand)/d(12CP demand) for expansions;
- when NCP-capping curtailment would occur and how it overlaps the E03 stress indicators.

Outputs: results/e05/table_s5.csv, results/e05/summary.json.
"""

from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from cpalloc.timeclock import STEP
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.events.stress import indicator_table, load_weighted_temperature
from cpflex.flex.facility import (
    UTILIZATION_PROFILES,
    FacilityParams,
    facility_profile,
    temperature_15min,
    utilization,
)
from cpflex.flex.llmbd import (
    binding_term,
    capping_curve,
    capturable_depth,
    expansion_derivative,
    ncp,
)
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
RATE_MW = 75_527.27  # 2026 postage-stamp rate, USD/MW-yr (PUCT Docket 59080)
THRESHOLD = 250.0  # USD/MWh
BASE_SEED = 58005
PERIODS = range(2016, 2027)
ZONES = ("NCENT", "FWEST", "COAST")
PUE0 = (1.10, 1.20, 1.35)
BETA = (0.0, 0.005, 0.01, 0.02)
IDLE = (0.3, 0.6)
KAPPAS = (0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0)
RESOLUTIONS = ("15", "30r", "30c", "60")
DEPTHS = np.round(np.arange(0.0025, 0.3001, 0.0025), 4)  # NCP reduction, in units of NCP15
EXP_SHARES = (0.25, 0.5, 1.0)
TIC_FACTORS = (1.0, 1.2)
LF_BINS = [0.0, 0.6, 0.7, 0.8, 0.9, 1.01]


def period_index(period: int) -> pd.DatetimeIndex:
    lo = pd.Timestamp(f"{period - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
    hi = pd.Timestamp(f"{period}-10-01").tz_localize(TZ).tz_convert("UTC")
    return pd.date_range(lo, hi + STEP, freq=STEP, inclusive="left")


def break_even_depth(depths: np.ndarray, energy: np.ndarray, limit: float) -> tuple[float, float]:
    """Largest depth with average break-even R x / E(x) >= threshold, and the same for the
    marginal break-even R dx / dE; both restricted to depths within ``limit``."""
    with np.errstate(divide="ignore", invalid="ignore"):
        avg = RATE_MW * depths / energy
        d_e = np.diff(np.r_[0.0, energy])
        marg = RATE_MW * np.diff(np.r_[0.0, depths]) / d_e
    ok_avg = (avg >= THRESHOLD) & (depths <= limit + 1e-12)
    ok_marg = np.cumprod((marg >= THRESHOLD) & (depths <= limit + 1e-12)).astype(bool)
    w_avg = float(depths[ok_avg].max()) if ok_avg.any() else 0.0
    w_marg = float(depths[ok_marg].max()) if ok_marg.any() else 0.0
    return w_avg, w_marg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    paths = {
        "weather": root / "data/interim/noaa/zone_temperature_hourly.parquet",
        "catalog": root / "data/processed/event_catalog_12cp.parquet",
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "native": root / "data/interim/ercot/native_load_hourly.parquet",
        "prices": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "adders": root / "data/interim/ercot/rt_price_adders_15min.parquet",
    }
    t = {k: pd.read_parquet(v) for k, v in paths.items()}
    catalog = t["catalog"]
    demand, _ = composite_demand(system_demand(t["fuel_mix"], t["eia930"]))
    ind = indicator_table(
        demand,
        t["fuel_mix"],
        t["prices"],
        t["adders"],
        load_weighted_temperature(t["weather"], t["native"]),
    )

    profile_rows, curve_rows, timing_rows = [], [], []
    for zone, period in itertools.product(ZONES, PERIODS):
        idx = period_index(period)
        temp = temperature_15min(t["weather"][zone].dropna(), idx)
        windows = catalog[catalog["period_end_year"] == period]["start_utc"]
        wpos = np.asarray((pd.DatetimeIndex(windows) - idx[0]) // STEP, dtype=int)
        flags = ind.reindex(idx)
        hours = idx.tz_convert(TZ).hour.to_numpy()
        for uname in UTILIZATION_PROFILES:
            rng = np.random.default_rng(
                np.random.SeedSequence(
                    [
                        BASE_SEED,
                        ZONES.index(zone),
                        period,
                        sorted(UTILIZATION_PROFILES).index(uname),
                    ]
                )
            )
            util = utilization(idx, uname, rng)
            for pue0, beta, idle in itertools.product(PUE0, BETA, IDLE):
                prm = FacilityParams(pue0=pue0, beta=beta, idle_share=idle, utilization=uname)
                p = facility_profile(temp, util, prm)
                d12 = float(np.mean((p[wpos] + p[wpos + 1]) / 2.0))
                rec = {
                    "zone": zone,
                    "period": period,
                    "utilization": uname,
                    "pue0": pue0,
                    "beta": beta,
                    "idle": idle,
                    "load_factor": float(p.mean()),
                    "d12": d12,
                }
                for res in RESOLUTIONS:
                    rec[f"ncp_{res}"] = ncp(p, res)
                profile_rows.append(rec)
                key = len(profile_rows) - 1
                for res in RESOLUTIONS:
                    energy = capping_curve(p, res, DEPTHS) if res != "30r" else None
                    if res == "30r":
                        energy = np.full(len(DEPTHS), np.inf)
                        for i, x in enumerate(DEPTHS):
                            energy[i] = capping_curve(p, "30r", np.array([x]))[0]
                            if RATE_MW * x / energy[i] < 0.5 * THRESHOLD:
                                break
                    curve_rows.append((key, res, energy))
                # Timing of capping curtailment at a 5 % depth (15-minute metering).
                cap = 1.0 - 0.05
                excess = np.maximum(p - cap, 0.0)
                tot = excess.sum()
                if tot > 0:
                    w = excess / tot
                    timing_rows.append(
                        {
                            "key": key,
                            "load_factor": rec["load_factor"],
                            **{
                                f"share_{f}": float(np.nansum(w * flags[f].to_numpy(dtype=float)))
                                for f in ("s_gross", "s_net", "s_price", "s_temp")
                            },
                            "share_hours_14_19": float(w[(hours >= 14) & (hours < 19)].sum()),
                        }
                    )
    prof = pd.DataFrame(profile_rows)
    curves = {(k, r): e for k, r, e in curve_rows}

    # Per kappa and resolution metrics.
    rows = []
    for key, pr in prof.iterrows():
        for kappa, res in itertools.product(KAPPAS, RESOLUTIONS):
            ncp_cpd = kappa * pr[f"ncp_{res}"]
            d12_cpd = kappa * pr["d12"]
            slice_cpd = capturable_depth(ncp_cpd)
            energy = curves[(key, res)]
            # depths are reductions of NCP_rho in NCP15 units; slice in the same units:
            w_avg, w_marg = break_even_depth(DEPTHS, energy, slice_cpd / kappa)
            rows.append(
                {
                    "key": key,
                    "kappa": kappa,
                    "resolution": res,
                    "binding": binding_term(ncp_cpd, d12_cpd),
                    "p2_violation": d12_cpd > ncp_cpd + 1e-12,
                    "omega_cpd": d12_cpd - ncp_cpd,
                    "slice_cpd": slice_cpd,
                    "w250_avg_cpd": kappa * w_avg,
                    "w250_marg_cpd": kappa * w_marg,
                    **{
                        f"dB_dcp12_s{s}_{b}_tic{f}": expansion_derivative(
                            d12_cpd, s if b == "inc" else 1.0, f
                        )
                        for s in EXP_SHARES
                        for b in ("inc", "tot")
                        for f in TIC_FACTORS
                    },
                }
            )
    met = pd.DataFrame(rows).merge(prof, left_on="key", right_index=True)
    met["lf_bin"] = pd.cut(
        met["load_factor"],
        LF_BINS,
        right=False,
        labels=["<0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", ">=0.9"],
    )

    # H2a: P2 on 15-minute and rolling 30-minute metering.
    h2a = met[met["resolution"].isin(["15", "30r"])]["p2_violation"].sum()
    omega = met[met["resolution"].isin(["30c", "60"])].groupby("resolution")["omega_cpd"]
    # H2b: archetypes with load factor >= 0.80.
    hi_lf = met[met["load_factor"] >= 0.80]
    w_by_res = hi_lf.groupby("resolution")["w250_avg_cpd"].max()
    worst = float(hi_lf[hi_lf["resolution"].isin(["15", "30r"])]["w250_avg_cpd"].max())
    verdict = "supported" if worst < 0.05 else "contradicted" if worst >= 0.15 else "inconclusive"
    # H2c: overview's 100 MW site, flat utilization, kappa = 1, cap at 85 MW (15-minute NCP).
    flat = prof[prof["utilization"] == "flat"]
    h2c = []
    for key, pr in flat.iterrows():
        energy = curves[(key, "15")]
        depth = 1.0 - 0.85
        i = int(np.argmin(np.abs(DEPTHS - depth)))
        e_mwh = energy[i] * 100.0  # kappa = 1, CPD = 100 MW
        h2c.append(
            {
                "load_factor": pr["load_factor"],
                "energy_mwh": e_mwh,
                "break_even_usd_mwh": RATE_MW * 15.0 / e_mwh,
            }
        )
    h2c = pd.DataFrame(h2c)

    table = (
        met.groupby(["utilization", "lf_bin", "kappa", "resolution"], observed=True)
        .agg(
            n=("key", "size"),
            share_binding_cpd=("binding", lambda s: float((s == "contracted_peak_demand").mean())),
            share_binding_ncp=("binding", lambda s: float((s == "ncp").mean())),
            share_binding_cp12=("binding", lambda s: float((s == "cp12").mean())),
            max_omega_cpd=("omega_cpd", "max"),
            median_w250_avg_cpd=("w250_avg_cpd", "median"),
            max_w250_avg_cpd=("w250_avg_cpd", "max"),
            max_w250_marg_cpd=("w250_marg_cpd", "max"),
        )
        .reset_index()
    )
    exp_cols = [c for c in met.columns if c.startswith("dB_dcp12")]
    timing = pd.DataFrame(timing_rows)
    timing_hi = timing[timing["load_factor"] >= 0.80]
    summary = {
        "status": {"h2a": "primary", "h2b_w250": "exploratory", "h2c": "primary"},
        "n_profile_years": int(len(prof)),
        "rate_usd_per_mw_yr": RATE_MW,
        "h2a": {
            "violations_15_and_30r": int(h2a),
            "verdict": "holds" if h2a == 0 else "fails",
            "omega_max_cpd": {r: float(v) for r, v in omega.max().items()},
            "share_omega_positive": {r: float((g > 1e-12).mean()) for r, g in omega},
        },
        "h2b": {
            "max_w250_avg_cpd_by_resolution_lf_ge_0.8": {r: float(v) for r, v in w_by_res.items()},
            "max_w250_marg_cpd_lf_ge_0.8": float(hi_lf["w250_marg_cpd"].max()),
            "worst_15_30r": worst,
            "verdict": verdict,
            "share_zero_w250_lf_ge_0.8": float((hi_lf["w250_avg_cpd"] == 0).mean()),
        },
        "h2c": {
            "profiles": int(len(h2c)),
            "load_factor_range": [float(h2c["load_factor"].min()), float(h2c["load_factor"].max())],
            "curtailed_energy_mwh_range": [
                float(h2c["energy_mwh"].min()),
                float(h2c["energy_mwh"].max()),
            ],
            "break_even_usd_mwh_range": [
                float(h2c["break_even_usd_mwh"].min()),
                float(h2c["break_even_usd_mwh"].max()),
            ],
            "annual_saving_usd_at_15_mw": RATE_MW * 15.0,
        },
        "binding_by_kappa_15": pd.crosstab(
            met.loc[met["resolution"] == "15", "kappa"],
            met.loc[met["resolution"] == "15", "binding"],
            normalize="index",
        )
        .round(4)
        .to_dict(orient="index"),
        "expansion_share_derivative_one": {
            c: float(met[met["resolution"] == "15"][c].mean()) for c in exp_cols
        },
        "capping_timing_lf_ge_0.8_depth_5pct": {
            c: float(timing_hi[c].mean()) for c in timing_hi.columns if c.startswith("share_")
        },
        "grid": {
            "zones": ZONES,
            "pue0": PUE0,
            "beta_per_degC_above_20C": BETA,
            "idle": IDLE,
            "utilization": sorted(UTILIZATION_PROFILES),
            "kappa": KAPPAS,
            "periods": [min(PERIODS), max(PERIODS)],
        },
        "notes": [
            "Facility parameters are scenario ranges, not estimates of any site.",
            "Break-even values are annual: R times the billed reduction over the "
            "curtailed energy, net of the energy price saved.",
        ],
    }
    out = root / "results/e05"
    out.mkdir(parents=True, exist_ok=True)
    tpath = out / "table_s5.csv"
    table.to_csv(tpath, index=False, float_format="%.6f")
    met.to_parquet(out / "profile_metrics.parquet")
    write_sidecar(
        root,
        out,
        experiment="E05",
        config={
            "rate_usd_per_mw_yr": RATE_MW,
            "threshold": THRESHOLD,
            "base_seed": BASE_SEED,
            "depth_step": 0.0025,
        },
        inputs=list(paths.values()),
        outputs=[tpath],
        results=summary,
    )
    for k in (
        "n_profile_years",
        "h2a",
        "h2b",
        "h2c",
        "binding_by_kappa_15",
        "capping_timing_lf_ge_0.8_depth_5pct",
    ):
        print(k, summary[k])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
