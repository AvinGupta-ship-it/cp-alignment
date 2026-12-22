"""E08: archetype comparison under the same tariff and information.

Archetypes (Component D; parameters are scenario constructions, not estimates of any site):

  A0  inflexible, flat utilization                                      no response
  A1  latency-sensitive inference, 10 % of facility demand curtailable,
      curtailed work lost                                               E-MY
  A2  AI training, on-off utilization, 80 % curtailable, work deferred
      within 72 h at 5 % restart energy and a deferral cost             E-RH
  A3  batch or HPC, diurnal utilization with headroom, 60 % curtailable,
      work deferred within 6, 24 or 72 h                                E-RH
  A4  interruptible mining, 95 % curtailable, work lost                 E-MY
  A5  partially flexible mixed site, 30 % shed on the overview's alert
      rule, work lost                                                   E-TH

Facility demand l0_t = (NCP/CPD) x facility_profile (PUE driven by zone temperature,
utilization profile), per MW of contracted demand; rebound is limited to CPD - l0_t.

Information is the same for every archetype: hour-level peak probabilities of the
recalibrated scenario model (M2iso) from the E06/E07 rolling fits with EIA-930 forecasts, two
decisions per operating day (15:00 on D-1 for intervals before 09:00 on D, 09:00 on D for the
rest), test years 2018-2026. Beyond the operating day the receding-horizon problem uses
climatology (M0) of the same test year and, under real-time exposure, day-ahead prices of the
operating day at the same hour. E-TH alerts every hour whose M1 day-of score exceeds the
threshold giving 10 alerted hours per month in training (20 and 40 as variants). PF solves
the same problems with the realized peaks and real-time prices.

Contracts: fixed-price hedge (energy carries no marginal price; v is net of the contract
price) and full real-time exposure at the hub average (decisions with day-ahead prices).
Rate: 2026 postage stamp for both rules. Envelopes: the value-of-computing range endpoints of
each archetype and the deadline grid of A3.
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpflex.decide import incentive_density, interval_peak_probability
from cpflex.decide.information import (
    DAY_OF_HOUR,
    alert_intervals,
    build_information,
    climatology_frame,
    month_peak_masks,
)
from cpflex.decide.workload import deferral_ledger, solve_deferral
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.flex.facility import (
    FacilityParams,
    facility_profile,
    temperature_15min,
    utilization,
)
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
YEARS = range(2015, 2027)
TEST_YEARS = range(2018, 2027)
TRAIN_START = pd.Timestamp("2015-01-01")
RATE_2026 = 75_527.27
RULES = {"4CP": ("ercot_4cp.yaml", 1, 4), "12CP": ("ercot_12cp_2026.yaml", 2, 12)}
MODEL = "M2iso"
BUDGETS = (5, 10, 20, 40)
SEED = 58008
STEPS_PER_H = 4


@dataclass(frozen=True)
class Archetype:
    name: str
    utilization: str
    zone: str
    pue0: float
    beta: float
    idle_share: float
    ncp_over_cpd: float
    flex_share: float
    deadline_h: float
    kappa: float
    defer_cost: float
    v: float
    v_range: tuple[float, float]
    policy: str  # none, my, rh, th
    alert_budget: int = 10


ARCHETYPES = [
    Archetype(
        "A0", "flat", "NCENT", 1.20, 0.010, 0.30, 0.95, 0.00, 0, 1.0, 0.0, 0.0, (0, 0), "none"
    ),
    Archetype(
        "A1",
        "diurnal_mid",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.10,
        0,
        1.0,
        0.0,
        5_000.0,
        (1_000.0, 20_000.0),
        "my",
    ),
    Archetype(
        "A2",
        "on_off",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.80,
        72,
        1.05,
        20.0,
        1_000.0,
        (200.0, 5_000.0),
        "rh",
    ),
    Archetype(
        "A3-6h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        6,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A3-24h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        24,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A3-72h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        72,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A4",
        "flat",
        "FWEST",
        1.10,
        0.005,
        0.05,
        0.95,
        0.95,
        0,
        1.0,
        0.0,
        100.0,
        (20.0, 150.0),
        "my",
    ),
    Archetype(
        "A5",
        "weekly",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.30,
        0,
        1.0,
        0.0,
        1_000.0,
        (200.0, 2_000.0),
        "th",
    ),
]
ARCHETYPES += [
    replace(ARCHETYPES[-1], name=f"A5-b{b}", alert_budget=b) for b in (20, 40)
]  # the mixed site with looser alert budgets


def axis() -> pd.DatetimeIndex:
    lo = pd.Timestamp(f"{TEST_YEARS.start}-01-01").tz_localize(TZ).tz_convert("UTC")
    hi = pd.Timestamp("2026-12-01").tz_localize(TZ).tz_convert("UTC")
    return pd.date_range(lo, hi, freq="15min", inclusive="left")


def facility_demand(arch: Archetype, ax: pd.DatetimeIndex, weather: pd.DataFrame) -> np.ndarray:
    temp = temperature_15min(weather[arch.zone].dropna(), ax)
    rng = np.random.default_rng(np.random.SeedSequence([SEED, sum(map(ord, arch.utilization))]))
    util = utilization(ax, arch.utilization, rng)
    prm = FacilityParams(arch.pue0, arch.beta, arch.idle_share, arch.utilization)
    return np.asarray(arch.ncp_over_cpd * facility_profile(temp, util, prm))


class RuleInfo:
    """Interval-level arrays on the analysis axis for one rule."""

    def __init__(self, rname, k, n_peaks, ax, windows, staged, dam, rt):
        self.name, self.k, self.n = rname, k, n_peaks
        self.ax = ax
        local = ax.tz_convert(TZ)
        self.local_day = pd.DatetimeIndex(local.tz_localize(None).normalize())
        self.hour = local.hour.to_numpy()
        self.year = local.year.to_numpy()
        ah, of = staged[(rname, "day_ahead_1500")], staged[(rname, "day_of_0900")]
        fa = pd.concat([ah[y].frames[MODEL] for y in sorted(ah)])
        fo = pd.concat([of[y].frames[MODEL] for y in sorted(of)])
        dens = lambda p: incentive_density(p, RATE_2026, n_peaks, k)  # noqa: E731
        self.pi_ah = dens(interval_peak_probability(ax, fa, k))
        self.pi_of = dens(interval_peak_probability(ax, fo, k))
        self.pi_my = np.where(self.hour < DAY_OF_HOUR, self.pi_ah, self.pi_of)
        # climatology of each test year's day-ahead M0, over the year and a spill of 4 days
        self.pi_clim = {}
        for y in sorted(ah):
            lo = pd.Timestamp(f"{y}-01-01").tz_localize(TZ).tz_convert("UTC")
            hi = pd.Timestamp(f"{y + 1}-01-05").tz_localize(TZ).tz_convert("UTC")
            sel = (ax >= lo) & (ax < hi)
            days = pd.DatetimeIndex(np.unique(self.local_day[sel]))
            frame = climatology_frame(ah[y].m0, days)
            arr = np.zeros(len(ax))
            arr[sel] = dens(interval_peak_probability(ax[sel], frame, k))
            self.pi_clim[y] = arr
        self.alert = {
            b: alert_intervals(ax, pd.concat([of[y].alerts[f"TH-M1-{b}"] for y in sorted(of)]))
            for b in BUDGETS
        }
        self.peak = np.zeros(len(ax), dtype=bool)
        self.month_slices = {}
        for (y, _m), (starts, mask) in month_peak_masks(windows, k).items():
            if y not in TEST_YEARS:
                continue
            i0 = ax.get_indexer([starts[0]])[0]
            if i0 < 0 or i0 + len(starts) > len(ax):
                continue
            self.peak[i0 : i0 + len(starts)] = mask
        for y in TEST_YEARS:
            for m in range(1, 13):
                lo = pd.Timestamp(year=y, month=m, day=1).tz_localize(TZ).tz_convert("UTC")
                hi = pd.Timestamp(year=y, month=m, day=1) + pd.offsets.MonthBegin(1)
                hi = hi.tz_localize(TZ).tz_convert("UTC")
                i0, i1 = ax.searchsorted(lo), ax.searchsorted(hi)
                if i1 > i0 and (i1 - i0) >= 0.9 * (hi - lo) / pd.Timedelta("15min"):
                    self.month_slices[(y, m)] = (int(i0), int(i1))
        self.pi_real = dens(self.peak.astype(float))
        self.rt = rt.reindex(ax).to_numpy()
        self.dam = dam.reindex(ax.floor("h")).to_numpy()
        # day-ahead price by local hour of each day, for persistence beyond the operating day
        dam_local = pd.DataFrame({"day": self.local_day, "hour": self.hour, "p": self.dam})
        self.dam_by_hour = (
            dam_local.pivot_table(index="day", columns="hour", values="p", aggfunc="mean")
            .reindex(columns=range(24))
            .ffill(axis=1)
            .bfill(axis=1)
        )
        # block boundaries: [00:00, 09:00) decided at 15:00 on D-1, [09:00, 24:00) at 09:00
        day_start = np.flatnonzero(np.r_[True, self.local_day[1:] != self.local_day[:-1]])
        self.blocks = []
        for j, s in enumerate(day_start):
            e = day_start[j + 1] if j + 1 < len(day_start) else len(ax)
            mid = s + int(np.searchsorted(self.hour[s:e] >= DAY_OF_HOUR, True))
            if mid > s:
                self.blocks.append((int(s), int(mid), int(e), "ah"))
            if e > mid:
                self.blocks.append((int(mid), int(e), int(e), "of"))


def decision_benefit(
    info: RuleInfo, s: int, e_day: int, h_end: int, stage_kind: str, exposed: bool
) -> np.ndarray:
    """Expected decision value b_t over the horizon [s, h_end) for a block starting at s in a
    day ending at e_day: the stage's own probabilities within the operating day, climatology
    after it; under exposure, day-ahead prices of the operating day, repeated by local hour
    after it."""
    y = int(info.year[s])
    split = min(e_day, h_end)
    own = info.pi_ah if stage_kind == "ah" else info.pi_of
    clim = info.pi_clim.get(y, np.zeros(len(info.ax)))
    b = np.concatenate([own[s:split], clim[split:h_end]])
    if exposed:
        day = info.local_day[s]
        row = info.dam_by_hour.loc[day].to_numpy() if day in info.dam_by_hour.index else None
        later = row[info.hour[split:h_end]] if row is not None else np.zeros(h_end - split)
        b = b + np.concatenate([info.dam[s:split], later])
    return np.nan_to_num(b)


def run_deferral(
    arch: Archetype, info: RuleInfo, l0: np.ndarray, exposed: bool, perfect: bool, v: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    n_ax = len(info.ax)
    d = int(arch.deadline_h * STEPS_PER_H)
    cap_x = arch.flex_share * l0
    cap_y = np.maximum(1.0 - l0, 0.0)
    x, yv, z = np.zeros(n_ax), np.zeros(n_ax), np.zeros(n_ax)
    cum_x = np.zeros(n_ax)  # cumulative deferred through each interval (filled as we go)
    settled = 0.0
    if perfect:
        b_all = info.pi_real + (np.nan_to_num(info.rt) if exposed else 0.0)
        blocks = [(i0, i1, i1, "pf") for (i0, i1) in sorted(info.month_slices.values())]
    else:
        blocks = info.blocks
    solves = 0
    for s, e, e_day, kind in blocks:
        h_end = min(e + d, n_ax)
        b = b_all[s:h_end] if perfect else decision_benefit(info, s, e_day, h_end, kind, exposed)
        before = cum_x[s - 1] if s > 0 else 0.0
        backlog = before - settled
        gain = b[: e - s].max() - arch.defer_cost - arch.kappa * b.min()
        if backlog <= 1e-12 and gain <= 0 and b[: e - s].max() - arch.defer_cost - v <= 0:
            cum_x[s:e] = before
            continue
        due = np.zeros(d)
        for t in range(min(d, h_end - s)):
            j = s + t - d
            due[t] = cum_x[j] if j >= 0 else 0.0
        sol = solve_deferral(
            b,
            cap_x[s:h_end],
            cap_y[s:h_end],
            d,
            arch.kappa,
            v,
            arch.defer_cost,
            before,
            settled,
            due,
        )
        solves += 1
        m = e - s
        x[s:e], yv[s:e], z[s:e] = sol.x[:m], sol.y[:m], sol.z[:m]
        cum_x[s:e] = before + np.cumsum(sol.x[:m])
        settled += float((sol.y[:m] / arch.kappa + sol.z[:m]).sum())
    return x, yv, z, solves


def run_lost(
    arch: Archetype, info: RuleInfo, l0: np.ndarray, exposed: bool, perfect: bool, v: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    depth = arch.flex_share * l0
    if arch.policy == "none":
        mask = np.zeros(len(l0), dtype=bool)
    elif perfect:
        mask = info.pi_real + (np.nan_to_num(info.rt) if exposed else 0.0) > v
    elif arch.policy == "th":
        mask = info.alert[arch.alert_budget].copy()
    else:
        mask = info.pi_my + (np.nan_to_num(info.dam) if exposed else 0.0) > v
    x = depth * mask
    return x, np.zeros(len(l0)), x.copy(), 0


def ledgers(arch, info, l0, x, y, z, exposed, v) -> list[dict]:
    rows = []
    for (yr, m), (i0, i1) in info.month_slices.items():
        price = np.nan_to_num(info.rt[i0:i1]) if exposed else None
        led = deferral_ledger(
            x[i0:i1],
            y[i0:i1],
            z[i0:i1],
            info.peak[i0:i1],
            RATE_2026,
            info.n,
            info.k,
            v,
            arch.defer_cost,
            price,
        )
        mask = info.peak[i0:i1]
        base = RATE_2026 / info.n * float(l0[i0:i1][mask].mean()) if mask.any() else 0.0
        rows.append(
            {
                "year": yr,
                "month": m,
                "has_peak": bool(mask.any()),
                "charge_base": base,
                **asdict(led),
                "net": led.net,
            }
        )
    return rows


_CTX: dict = {}


def _task(t: tuple) -> list[dict]:
    ai, v_label, v, rname, contract, perfect = t
    arch = ARCHETYPES[ai]
    info = _CTX["infos"][rname]
    l0 = _CTX["l0"][arch.name]
    exposed = contract == "exposed"
    runner = run_deferral if arch.policy == "rh" else run_lost
    x, y, z, solves = runner(arch, info, l0, exposed, perfect, v)
    rows = [
        {
            "archetype": arch.name,
            "v_case": v_label,
            "v": v,
            "rule": rname,
            "contract": contract,
            "information": "PF" if perfect else "public",
            "solves": solves,
            **rec,
        }
        for rec in ledgers(arch, info, l0, x, y, z, exposed, v)
    ]
    print(
        arch.name,
        v_label,
        rname,
        contract,
        "PF" if perfect else "public",
        "solves",
        solves,
        flush=True,
    )
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    paths = {
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "rt": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "dam": root / "data/interim/ercot/dam_hub_prices_hourly.parquet",
        "weather": root / "data/interim/noaa/zone_temperature_hourly.parquet",
    }
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(pd.read_parquet(paths["fuel_mix"]), eia))
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    rules = {
        rname: (cpalloc.load_cp(root / "specs/rules" / spec), k)
        for rname, (spec, k, _) in RULES.items()
    }
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = axis()
    infos = {
        rname: RuleInfo(rname, k, n, ax, windows[rname], staged, dam, rt)
        for rname, (_, k, n) in RULES.items()
    }
    _CTX["infos"] = infos
    _CTX["l0"] = {a.name: facility_demand(a, ax, weather) for a in ARCHETYPES}
    tasks = []
    for ai, arch in enumerate(ARCHETYPES):
        for v_label, v in (
            ("central", arch.v),
            ("low", arch.v_range[0]),
            ("high", arch.v_range[1]),
        ):
            if v_label != "central" and (arch.policy == "none" or arch.name.startswith("A3")):
                continue  # no v dependence (A0) or rare abandonment with ample headroom (A3)
            for rname in RULES:
                for contract in ("hedged", "exposed"):
                    if v_label != "central" and contract == "exposed":
                        continue
                    for perfect in (False, True):
                        tasks.append((ai, v_label, v, rname, contract, perfect))
    # longest tasks first so the two workers finish together
    tasks.sort(key=lambda t: (ARCHETYPES[t[0]].policy != "rh", t[5], t[4] != "exposed"))
    with mp.get_context("fork").Pool(2) as pool:
        runs = [row for rows in pool.imap_unordered(_task, tasks) for row in rows]
    months = pd.DataFrame(runs)
    keys = ["archetype", "v_case", "v", "rule", "contract", "information"]
    annual = (
        months.groupby([*keys, "year"])
        .agg(
            net=("net", "sum"),
            transmission_savings=("transmission_savings", "sum"),
            energy_savings=("energy_savings", "sum"),
            deferral_cost=("deferral_cost", "sum"),
            lost_value=("lost_value", "sum"),
            deferred_mwh=("deferred_mwh", "sum"),
            rebound_mwh=("rebound_mwh", "sum"),
            lost_mwh=("lost_mwh", "sum"),
            reduction=("determinant_reduction_mw", "sum"),
            charge_base=("charge_base", "sum"),
        )
        .reset_index()
    )
    annual["charge_with_response"] = annual["charge_base"] - annual["transmission_savings"]
    pf = months[months["information"] == "PF"].set_index([*keys[:-1], "year", "month"])
    pf = pf.sort_index()
    pub = months[months["information"] == "public"].set_index([*keys[:-1], "year", "month"])
    pub_red = pub["determinant_reduction_mw"].reindex(pf.index)
    pf_red = pf["determinant_reduction_mw"]
    cap = (pub_red >= 0.99 * pf_red) & pf["has_peak"] & (pf_red > 0)
    captured = cap.groupby(level=[0, 1, 2, 3, 4]).agg(["sum", "size"])
    peaks = pf["has_peak"].groupby(level=[0, 1, 2, 3, 4]).sum()

    def q(s: pd.Series, p: float) -> float:
        return float(s.quantile(p))

    table = []
    for key, g in annual.groupby(keys):
        rec = dict(zip(keys, key, strict=True))
        rec["years"] = int(g["year"].nunique())
        for col in (
            "net",
            "transmission_savings",
            "energy_savings",
            "deferral_cost",
            "lost_value",
            "deferred_mwh",
            "rebound_mwh",
            "lost_mwh",
            "charge_base",
            "charge_with_response",
        ):
            rec[f"{col}_median"] = q(g[col], 0.5)
            rec[f"{col}_q25"] = q(g[col], 0.25)
            rec[f"{col}_q75"] = q(g[col], 0.75)
        lost = g["lost_mwh"].sum()
        arch = next(a for a in ARCHETYPES if a.name == rec["archetype"])
        rec["v_star"] = (
            float((g["transmission_savings"].sum() + g["energy_savings"].sum()) / lost)
            if lost > 0 and arch.deadline_h == 0
            else float("nan")
        )
        deferred = g["deferred_mwh"].sum()
        rec["net_per_deferred_mwh"] = float(g["net"].sum() / deferred) if deferred else np.nan
        red = g["reduction"].sum() / (4 if rec["rule"] == "4CP" else 12)
        rec["H"] = float(g["deferred_mwh"].sum() / red) if red > 0 else float("nan")
        ck = tuple(key[:-1])
        if key[-1] == "public" and ck in captured.index:
            rec["peaks_captured"] = int(captured.loc[ck, "sum"])
            rec["peaks"] = int(peaks.loc[ck])
        table.append(rec)
    s9 = pd.DataFrame(table)
    out = root / "results/e08"
    out.mkdir(parents=True, exist_ok=True)
    p9 = out / "table_s9.csv"
    pa = out / "annual_values.csv"
    pm = out / "month_values.csv"
    s9.to_csv(p9, index=False, float_format="%.4f")
    annual.to_csv(pa, index=False, float_format="%.4f")
    months.to_csv(pm, index=False, float_format="%.5f")
    central = s9[s9["v_case"] == "central"]
    tot = (
        annual[annual["v_case"] == "central"]
        .pivot_table(
            index=["archetype", "rule", "contract"],
            columns="information",
            values="net",
            aggfunc="sum",
        )
        .reset_index()
    )
    results = {
        "net_median_central": {
            f"{r.archetype}/{r.rule}/{r.contract}/{r.information}": float(r.net_median)
            for r in central.itertuples()
        },
        "share_of_pf_central": {
            f"{r.archetype}/{r.rule}/{r.contract}": (float(r.public / r.PF) if r.PF > 0 else None)
            for r in tot.itertuples()
        },
        "notes": [
            "Archetype parameters are scenario constructions spanning Component D's ranges, "
            "not estimates of any facility.",
            "Under the fixed-price hedge energy carries no marginal price, so v is net of the "
            "contract energy price and rebound energy is not charged.",
            "Rebound is limited to contracted demand; covered loads (LLMBD) are analyzed in "
            "E05 and E10.",
            "Information is public and identical across archetypes; operators with better "
            "forecasts or intraday updating could capture more.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E08",
        config={
            "archetypes": [asdict(a) for a in ARCHETYPES],
            "test_years": list(TEST_YEARS),
            "model": MODEL,
            "alert_rule": "M1 day-of score, budgets as in the archetype table",
            "status": {"A5-b20": "exploratory", "A5-b40": "exploratory", "other": "primary"},
            "rate_2026": RATE_2026,
            "seed": SEED,
        },
        inputs=list(paths.values()),
        outputs=[p9, pa, pm],
        results=results,
    )
    cols = [
        "archetype",
        "rule",
        "contract",
        "information",
        "net_median",
        "net_q25",
        "net_q75",
        "deferred_mwh_median",
        "rebound_mwh_median",
        "lost_mwh_median",
        "v_star",
        "H",
        "peaks_captured",
        "peaks",
    ]
    print(central[cols].round(1).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
