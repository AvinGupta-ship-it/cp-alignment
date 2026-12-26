"""Response-aware public information (framework §8).

Agents that anticipate the aggregate response re-evaluate the same fitted models with
forecasts that include it: for each operating day the stage's hourly forecast becomes the
forecast plus the expected hourly change of that day, which moves the forecast reference
(maximum over actionable hours) and the forecast peak hour, and the running maximum of
completed windows is taken on the baseline path plus the expected change. Fitted scenario
trajectories, hour distributions and recalibration maps stay as fitted on historical data.
With no response the densities equal the public densities of the decision simulations.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cpflex.aggregate.peaks import MonthWindows, window_means
from cpflex.decide.information import DAY_OF_HOUR
from cpflex.forecast.metrics import isotonic_apply
from cpflex.forecast.models import actionable_mask
from cpflex.forecast.rolling import YearFit

__all__ = ["ResponseAwareInfo"]

TZ = "America/Chicago"
DELTA_H = 0.25


@dataclass
class _Stage:
    decision_hour: int
    offset_days: int
    relative: bool
    day_of_row: np.ndarray  # per axis interval: stage row of its local day, or -1
    rows_day_id: np.ndarray  # per row: axis-day id of the operating day
    f: np.ndarray  # rows x 24 hourly forecast (NaN where not used)
    month_ref: np.ndarray  # per row: index into the month list, or -1
    n_done: np.ndarray  # per row: number of completed windows of its month at decision time
    year: np.ndarray
    month: np.ndarray
    month_class: np.ndarray
    weekend: np.ndarray
    days_remaining: np.ndarray
    lookup: dict[tuple[int, int, int], np.ndarray]  # (year, month, r) -> sorted u
    knots: dict[int, tuple[np.ndarray, np.ndarray] | None]
    hours: dict[int, dict[tuple[str | int, bool], np.ndarray]]  # year -> hour table


class ResponseAwareInfo:
    """Densities of expected incentive for one rule as a function of the expected change."""

    def __init__(
        self,
        k: int,
        n_peaks: int,
        ax: pd.DatetimeIndex,
        months: list[MonthWindows],
        fits: dict[str, dict[int, YearFit]],
    ) -> None:
        self.k, self.n_peaks, self.ax = k, n_peaks, ax
        self.months = months
        self.month_index = {(m.year, m.month): i for i, m in enumerate(months)}
        local = ax.tz_convert(TZ)
        day = pd.DatetimeIndex(local.tz_localize(None).normalize())
        self.hour = local.hour.to_numpy()
        self.days, self.day_id = np.unique(day.to_numpy(), return_inverse=True)
        keys = pd.MultiIndex.from_arrays([day, self.hour])
        self.slots = pd.Series(1, index=keys).groupby(level=[0, 1]).transform("size").to_numpy()
        self.stages = {name: self._stage(f) for name, f in fits.items()}

    def _stage(self, fits: dict[int, YearFit]) -> _Stage:
        years = sorted(fits)
        test = pd.concat([fits[y].test for y in years], ignore_index=True)
        m2 = {y: fits[y].m2 for y in years}
        first = m2[years[0]]
        n = len(test)
        f = np.full((n, 24), np.nan)
        for i, fh in enumerate(test["f_hourly"]):
            for h, val in fh.items():
                f[i, int(h)] = val
        day_pos = {pd.Timestamp(d): i for i, d in enumerate(self.days)}
        rows_day_id = np.array([day_pos.get(pd.Timestamp(d), -1) for d in test["day"]])
        day_of_row = np.full(len(self.days), -1)
        ok = rows_day_id >= 0
        day_of_row[rows_day_id[ok]] = np.flatnonzero(ok)
        month_ref = np.array(
            [
                self.month_index.get((int(y), int(m)), -1)
                for y, m in zip(test["year"], test["month"], strict=True)
            ]
        )
        n_done = np.zeros(n, dtype=int)
        for i, (mref, s) in enumerate(zip(month_ref, test["decision_utc"], strict=True)):
            if mref < 0:
                continue
            mw = self.months[mref]
            ends = self.ax[mw.start_pos] + pd.Timedelta(minutes=15 * self.k)
            n_done[i] = int(ends.searchsorted(pd.Timestamp(s), side="right"))
        lookup: dict[tuple[int, int, int], np.ndarray] = {}
        for y in years:
            mdl = m2[y]
            for mon in np.unique(test.loc[test["year"] == y, "month"]):
                sel = mdl.month == int(mon)
                today, traj = mdl.today[sel], mdl.traj[sel]
                rs = np.unique(
                    test.loc[(test["year"] == y) & (test["month"] == mon), "days_remaining"]
                )
                for r in rs:
                    r = int(r)
                    if r:
                        fut = traj[:, :r]
                        keep = np.isfinite(fut).all(axis=1)
                        t_, rest = today[keep], fut[keep].max(axis=1)
                        u = np.where(t_ > rest, t_, -np.inf)
                    else:
                        u = today.copy()
                    lookup[(y, int(mon), r)] = np.sort(u)
        return _Stage(
            decision_hour=first.decision_hour,
            offset_days=first.offset_days,
            relative=first.hours.relative,
            day_of_row=day_of_row,
            rows_day_id=rows_day_id,
            f=f,
            month_ref=month_ref,
            n_done=n_done,
            year=test["year"].to_numpy(dtype=int),
            month=test["month"].to_numpy(dtype=int),
            month_class=test["month_class"].to_numpy(),
            weekend=test["weekend"].to_numpy(dtype=bool),
            days_remaining=test["days_remaining"].to_numpy(dtype=int),
            lookup=lookup,
            knots={y: fits[y].knots for y in years},
            hours={y: m2[y].hours.table for y in years},
        )

    def hourly_change(self, change: np.ndarray) -> np.ndarray:
        """Mean change by axis local day and hour (days x 24)."""
        idx = self.day_id * 24 + self.hour
        tot = np.bincount(idx, weights=change, minlength=len(self.days) * 24)
        cnt = np.bincount(idx, minlength=len(self.days) * 24)
        return np.divide(tot, cnt, out=np.zeros_like(tot), where=cnt > 0).reshape(-1, 24)

    def running_max(self, change: np.ndarray) -> list[np.ndarray]:
        """Cumulative maximum of adjusted window means per month."""
        return [np.maximum.accumulate(m.value + window_means(change, m)) for m in self.months]

    def stage_probability(
        self, name: str, change: np.ndarray, hourly: np.ndarray, cum: list[np.ndarray]
    ) -> np.ndarray:
        """Interval probabilities of the peak set for one stage."""
        st = self.stages[name]
        n = len(st.year)
        f = st.f.copy()
        ok_day = st.rows_day_id >= 0
        f[ok_day] += np.where(np.isnan(f[ok_day]), np.nan, hourly[st.rows_day_id[ok_day]])
        has = np.isfinite(f).any(axis=1)
        f_ref = np.full(n, np.nan)
        f_ref[has] = np.nanmax(f[has], axis=1)
        f_pk = np.full(n, -1)
        f_pk[has] = np.nanargmax(f[has], axis=1)
        act = actionable_mask(st.decision_hour, st.offset_days)
        q = np.zeros((n, 24))
        for i in range(n):
            if not has[i] or f_ref[i] <= 0:
                continue
            u = st.lookup.get((int(st.year[i]), int(st.month[i]), int(st.days_remaining[i])))
            if u is None or len(u) == 0:
                continue
            rm = -np.inf
            if st.month_ref[i] >= 0 and st.n_done[i] > 0:
                rm = float(cum[st.month_ref[i]][st.n_done[i] - 1])
            thr = np.log(rm / f_ref[i]) if np.isfinite(rm) else -np.inf
            p = (len(u) - np.searchsorted(u, thr, side="right")) / len(u)
            kn = st.knots[int(st.year[i])]
            if kn is not None:
                p = float(isotonic_apply(kn, np.array([p]))[0])
            table = st.hours[int(st.year[i])]
            if st.relative:
                dist = table.get((st.month_class[i], bool(st.weekend[i])), np.full(24, 1 / 24))
                h = np.zeros(24)
                off = np.arange(24) - int(f_pk[i])
                good = (off >= -12) & (off <= 11)
                h[good] = dist[off[good] + 12]
            else:
                h = table.get((int(st.month[i]), bool(st.weekend[i])), np.full(24, 1 / 24)).copy()
            h = h * act
            q[i] = p * h / max(float(h.sum()), 1e-12)
        rows = st.day_of_row[self.day_id]
        qa = np.where(rows >= 0, q[np.maximum(rows, 0), self.hour], 0.0)
        p_start = qa / self.slots
        out = np.zeros(len(self.ax))
        for j in range(self.k):
            out[j:] += p_start[: len(self.ax) - j]
        return out

    def densities(self, change: np.ndarray, rate: float) -> np.ndarray:
        """Combined public density (USD/MWh): day-ahead stage before 09:00, day-of after."""
        hourly = self.hourly_change(change)
        cum = self.running_max(change)
        scale = rate / (self.n_peaks * self.k * DELTA_H)
        pa = self.stage_probability("day_ahead_1500", change, hourly, cum)
        po = self.stage_probability("day_of_0900", change, hourly, cum)
        return np.where(self.hour < DAY_OF_HOUR, pa, po) * scale
