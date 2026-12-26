"""Archetype operating simulations on a common 15-minute axis (Components D and E).

An archetype is a facility profile plus a flexibility mechanism. Policies:

  none  no response
  my    P6 rule on expected incentive densities; curtailed work is lost at v
  th    curtail on alerts of the overview's rule; work lost at v
  rh    receding-horizon deferral (LP, or MILP with hourly pauses when ``min_pause_h`` > 0)

Public information: two decisions per operating day (15:00 on D-1 for intervals before 09:00
on D, 09:00 on D for the rest), hour probabilities of one forecast model, climatology beyond
the operating day, day-ahead prices for the operating day repeated by hour beyond it. Perfect
foresight uses the realized peaks and real-time prices.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from cpflex.decide.information import (
    DAY_OF_HOUR,
    StagedYear,
    alert_intervals,
    climatology_frame,
    month_peak_masks,
)
from cpflex.decide.intervals import interval_peak_probability
from cpflex.decide.policies import incentive_density
from cpflex.decide.workload import deferral_ledger, solve_deferral, solve_deferral_pauses
from cpflex.flex.facility import FacilityParams, facility_profile, temperature_15min, utilization

__all__ = [
    "Archetype",
    "RuleInfo",
    "analysis_axis",
    "decision_benefit",
    "facility_demand",
    "month_ledgers",
    "run_deferral",
    "run_lost",
]

TZ = "America/Chicago"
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
    policy: str  # none, my, th, rh
    alert_budget: int = 10
    min_pause_h: int = 0  # > 0 selects the hourly pause model for rh
    restart_h: float = 0.0  # hours of flexible demand redone after each pause


def analysis_axis(first_year: int, end: str) -> pd.DatetimeIndex:
    """15-minute UTC starts from local 1 January of ``first_year`` to local ``end``."""
    lo = pd.Timestamp(f"{first_year}-01-01").tz_localize(TZ).tz_convert("UTC")
    hi = pd.Timestamp(end).tz_localize(TZ).tz_convert("UTC")
    return pd.date_range(lo, hi, freq="15min", inclusive="left")


def facility_demand(
    arch: Archetype, ax: pd.DatetimeIndex, weather: pd.DataFrame, seed: int
) -> np.ndarray:
    """Facility demand per MW of contracted demand."""
    temp = temperature_15min(weather[arch.zone].dropna(), ax)
    rng = np.random.default_rng(np.random.SeedSequence([seed, sum(map(ord, arch.utilization))]))
    util = utilization(ax, arch.utilization, rng)
    prm = FacilityParams(arch.pue0, arch.beta, arch.idle_share, arch.utilization)
    return np.asarray(arch.ncp_over_cpd * facility_profile(temp, util, prm))


class RuleInfo:
    """Interval-level information and outcome arrays on the analysis axis for one rule."""

    def __init__(
        self,
        rname: str,
        k: int,
        n_peaks: int,
        ax: pd.DatetimeIndex,
        windows: pd.DataFrame,
        staged: dict[tuple[str, str], dict[int, StagedYear]],
        dam: pd.Series,
        rt: pd.Series,
        rate: float,
        model: str,
        budgets: tuple[int, ...],
        test_years: range,
    ) -> None:
        self.name, self.k, self.n, self.rate = rname, k, n_peaks, rate
        self.ax = ax
        local = ax.tz_convert(TZ)
        self.local_day = pd.DatetimeIndex(local.tz_localize(None).normalize())
        self.hour = local.hour.to_numpy()
        self.year = local.year.to_numpy()
        ah, of = staged[(rname, "day_ahead_1500")], staged[(rname, "day_of_0900")]
        fa = pd.concat([ah[y].frames[model] for y in sorted(ah)])
        fo = pd.concat([of[y].frames[model] for y in sorted(of)])

        def dens(p: np.ndarray) -> np.ndarray:
            return incentive_density(p, rate, n_peaks, k)

        self.pi_ah = dens(interval_peak_probability(ax, fa, k))
        self.pi_of = dens(interval_peak_probability(ax, fo, k))
        self.pi_my = np.where(self.hour < DAY_OF_HOUR, self.pi_ah, self.pi_of)
        # climatology of each test year's day-ahead M0, over the year and a spill of 4 days
        self.pi_clim: dict[int, np.ndarray] = {}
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
            for b in budgets
        }
        self.peak = np.zeros(len(ax), dtype=bool)
        self.month_slices: dict[tuple[int, int], tuple[int, int]] = {}
        for (y, _m), (starts, mask) in month_peak_masks(windows, k).items():
            if y not in test_years:
                continue
            i0 = ax.get_indexer([starts[0]])[0]
            if i0 < 0 or i0 + len(starts) > len(ax):
                continue
            self.peak[i0 : i0 + len(starts)] = mask
        for y in test_years:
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
        dam_local = pd.DataFrame({"day": self.local_day, "hour": self.hour, "p": self.dam})
        self.dam_by_hour = (
            dam_local.pivot_table(index="day", columns="hour", values="p", aggfunc="mean")
            .reindex(columns=range(24))
            .ffill(axis=1)
            .bfill(axis=1)
        )
        # blocks: [00:00, 09:00) decided at 15:00 on D-1, [09:00, 24:00) decided at 09:00
        day_start = np.flatnonzero(np.r_[True, self.local_day[1:] != self.local_day[:-1]])
        self.blocks: list[tuple[int, int, int, str]] = []
        for j, s in enumerate(day_start):
            e = day_start[j + 1] if j + 1 < len(day_start) else len(ax)
            mid = s + int(np.searchsorted(self.hour[s:e] >= DAY_OF_HOUR, True))
            if mid > s:
                self.blocks.append((int(s), int(mid), int(e), "ah"))
            if e > mid:
                self.blocks.append((int(mid), int(e), int(e), "of"))


def decision_benefit(
    info: RuleInfo,
    s: int,
    e_day: int,
    h_end: int,
    stage_kind: str,
    exposed: bool,
    cp: bool = True,
) -> np.ndarray:
    """Expected decision value b_t over [s, h_end) for a block starting at s in a day ending at
    e_day: the stage's own peak probabilities within the operating day and climatology after
    it (omitted when ``cp`` is False); under exposure, day-ahead prices of the operating day,
    repeated by local hour after it."""
    y = int(info.year[s])
    split = min(e_day, h_end)
    b: np.ndarray
    if cp:
        own = info.pi_ah if stage_kind == "ah" else info.pi_of
        clim = info.pi_clim.get(y, np.zeros(len(info.ax)))
        b = np.concatenate([own[s:split], clim[split:h_end]])
    else:
        b = np.zeros(h_end - s)
    if exposed:
        day = info.local_day[s]
        row = info.dam_by_hour.loc[day].to_numpy() if day in info.dam_by_hour.index else None
        later = row[info.hour[split:h_end]] if row is not None else np.zeros(h_end - split)
        b = b + np.concatenate([info.dam[s:split], later])
    return np.asarray(np.nan_to_num(b), dtype=float)


def run_deferral(
    arch: Archetype,
    info: RuleInfo,
    l0: np.ndarray,
    exposed: bool,
    perfect: bool,
    v: float,
    cp: bool = True,
    rebound_cap: np.ndarray | None = None,
    forced: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Receding-horizon deferral. Rebound is capped at contracted demand unless
    ``rebound_cap`` (MW per MW, per interval) is given. ``forced`` (boolean per interval)
    marks instructed deployments, where the whole flexible share is deferred (LP model only).
    Perfect foresight solves monthly blocks with the LP and daily blocks with the pause
    model."""
    n_ax = len(info.ax)
    d = int(arch.deadline_h * STEPS_PER_H)
    cap_x = arch.flex_share * l0
    cap_y = np.maximum(1.0 - l0, 0.0) if rebound_cap is None else np.maximum(rebound_cap, 0.0)
    pauses = arch.min_pause_h > 0
    x, yv, z = np.zeros(n_ax), np.zeros(n_ax), np.zeros(n_ax)
    cum_x = np.zeros(n_ax)
    settled = 0.0
    paused = False
    restart_work = arch.restart_h * STEPS_PER_H * arch.flex_share * float(l0.max())
    b_all: np.ndarray | None = None
    if perfect:
        real = info.pi_real if cp else np.zeros(n_ax)
        b_all = real + (np.nan_to_num(info.rt) if exposed else np.zeros(n_ax))
    if perfect and not pauses:
        blocks = [(i0, i1, i1, "pf") for (i0, i1) in sorted(info.month_slices.values())]
    else:
        blocks = info.blocks
    solves = 0
    for s, e, e_day, kind in blocks:
        h_end = min(e + d, n_ax)
        if b_all is not None:
            b = b_all[s:h_end]
        else:
            b = decision_benefit(info, s, e_day, h_end, kind, exposed, cp)
        before = cum_x[s - 1] if s > 0 else 0.0
        backlog = before - settled
        gain = b[: e - s].max() - arch.defer_cost - arch.kappa * b.min()
        must = forced is not None and bool(forced[s:h_end].any())
        if (
            not must
            and backlog <= 1e-12
            and gain <= 0
            and b[: e - s].max() - arch.defer_cost - v <= 0
        ):
            cum_x[s:e] = before
            paused = False
            continue
        due = np.zeros(d)
        for t in range(min(d, h_end - s)):
            j = s + t - d
            due[t] = cum_x[j] if j >= 0 else 0.0
        if pauses:
            sol, _ = solve_deferral_pauses(
                b,
                cap_x[s:h_end],
                cap_y[s:h_end],
                d,
                v,
                arch.defer_cost,
                before,
                settled,
                due,
                restart_work,
                arch.min_pause_h,
                paused,
                pausable_hours=(e - s) // STEPS_PER_H,
            )
        else:
            floor = None
            if forced is not None:
                floor = np.where(forced[s:h_end], cap_x[s:h_end], 0.0)
                floor[e - s :] = 0.0  # only this block's deployments bind now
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
                defer_floor=floor,
            )
        solves += 1
        m = e - s
        x[s:e], yv[s:e], z[s:e] = sol.x[:m], sol.y[:m], sol.z[:m]
        added = np.cumsum(sol.x[:m])
        if pauses:  # restart work enters the deferred total at each pause start
            hours = sol.x[:m].reshape(-1, STEPS_PER_H).max(axis=1) > 0
            prev = np.r_[paused, hours[:-1]]
            starts = np.repeat(hours & ~prev, STEPS_PER_H)
            first = np.zeros(m, dtype=bool)
            first[::STEPS_PER_H] = True
            added = added + restart_work * np.cumsum(starts & first)
            paused = bool(hours[-1]) if len(hours) else paused
        cum_x[s:e] = before + added
        settled += float((sol.y[:m] / (1.0 if pauses else arch.kappa) + sol.z[:m]).sum())
    return x, yv, z, solves


def run_lost(
    arch: Archetype,
    info: RuleInfo,
    l0: np.ndarray,
    exposed: bool,
    perfect: bool,
    v: float,
    cp: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Curtailment without recovery: the P6 rule (``my``), alerts (``th``) or nothing."""
    depth = arch.flex_share * l0
    n = len(l0)
    pi_real = info.pi_real if cp else np.zeros(n)
    pi_my = info.pi_my if cp else np.zeros(n)
    rt = np.nan_to_num(info.rt) if exposed else np.zeros(n)
    dam = np.nan_to_num(info.dam) if exposed else np.zeros(n)
    mask: np.ndarray
    if arch.policy == "none":
        mask = np.zeros(n, dtype=bool)
    elif perfect:
        mask = np.asarray(pi_real + rt > v)
    elif arch.policy == "th":
        mask = info.alert[arch.alert_budget].copy()
    else:
        mask = np.asarray(pi_my + dam > v)
    x = depth * mask
    return x, np.zeros(len(l0)), x.copy(), 0


def month_ledgers(
    arch: Archetype,
    info: RuleInfo,
    l0: np.ndarray,
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    exposed: bool,
    v: float,
) -> list[dict[str, object]]:
    """Ledger per month of the rule's billing (non-covered load)."""
    rows = []
    for (yr, m), (i0, i1) in info.month_slices.items():
        price = np.nan_to_num(info.rt[i0:i1]) if exposed else None
        led = deferral_ledger(
            x[i0:i1],
            y[i0:i1],
            z[i0:i1],
            info.peak[i0:i1],
            info.rate,
            info.n,
            info.k,
            v,
            arch.defer_cost,
            price,
        )
        mask = info.peak[i0:i1]
        base = info.rate / info.n * float(l0[i0:i1][mask].mean()) if mask.any() else 0.0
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
