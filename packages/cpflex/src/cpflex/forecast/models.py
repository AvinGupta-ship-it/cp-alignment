"""Peak-probability models (Component C).

M0 climatology: Pr(day D holds the actionable month peak) is the training frequency of that
event for the calendar month and day type (weekday or weekend). No forecast is used.

M1 alert rule: hour h is scored by the forecast for h divided by the running maximum (the
overview's rule); it ranks hours for alert budgets and gives no probability.

M2 scenario model: today's actionable maximum and the maxima of the remaining days of the
month are expressed as log ratios to the reference forecast. The scenarios are the joint
trajectories (that day's ratio and the following days' ratios) of every training day in the
same calendar month, which keeps the dependence between today's forecast error and the
weather regime that follows. Pr(peak) is the share of scenarios in which today's actionable
maximum exceeds both the running maximum and every remaining day. Trajectories never extend
past the end of the training period.

Within the day, hour probabilities come from the training distribution of the peak hour
relative to the forecast peak hour when the forecast covers the operating day itself, or from
the peak-hour distribution of the calendar month and day type when it does not (the
EIA-930 day-ahead variant, which only sees the forecast for the previous day).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = ["Climatology", "HourDistribution", "ScenarioModel", "ThresholdRule", "actionable_mask"]

HOURS = np.arange(24)
MAX_LAG = 31


def actionable_mask(decision_hour: int, offset_days: int) -> np.ndarray:
    return decision_hour <= HOURS if offset_days == 0 else np.ones(24, dtype=bool)


class HourDistribution:
    """Distribution of the peak hour, absolute or relative to the forecast peak hour."""

    def __init__(self, relative: bool) -> None:
        self.relative = relative
        self.table: dict[tuple[str | int, bool], np.ndarray] = {}

    def fit(self, train: pd.DataFrame) -> HourDistribution:
        t = train[train["outcome"]]
        if self.relative:  # days without a forecast carry f_peak_hour = -1
            t = t[t["f_peak_hour"] >= 0]
        key = "month_class" if self.relative else "month"
        for (k, weekend), g in t.groupby([key, "weekend"]):
            if self.relative:
                off = np.clip((g["peak_hour"] - g["f_peak_hour"]).to_numpy() + 12, 0, 23)
                counts = np.bincount(off, minlength=24).astype(float)
            else:
                counts = np.bincount(g["peak_hour"].to_numpy(), minlength=24).astype(float)
            counts += 0.5
            self.table[(k, bool(weekend))] = counts / counts.sum()
        return self

    def probs(self, row: pd.Series) -> np.ndarray:
        k = row["month_class"] if self.relative else int(row["month"])
        dist = self.table.get((k, bool(row["weekend"])), np.full(24, 1 / 24))
        if not self.relative:
            return dist.copy()
        out = np.zeros(24)
        off = HOURS - int(row["f_peak_hour"])
        ok = (off >= -12) & (off <= 11)
        out[ok] = dist[off[ok] + 12]
        return out


class _HourScores:
    decision_hour: int
    offset_days: int
    hours: HourDistribution

    def prob(self, row: pd.Series) -> float:
        raise NotImplementedError

    def hour_scores(self, row: pd.Series, p: float | None = None) -> np.ndarray:
        """Pr(peak window starts in hour h), h = 0..23; ``p`` replaces the model's day
        probability (for recalibrated variants)."""
        if p is None:
            p = self.prob(row)
        if not np.isfinite(p):
            return np.zeros(24)
        h = self.hours.probs(row) * actionable_mask(self.decision_hour, self.offset_days)
        return np.asarray(p * h / max(float(h.sum()), 1e-12), dtype=float)


class Climatology(_HourScores):
    """M0."""

    def fit(self, train: pd.DataFrame, decision_hour: int, offset_days: int) -> Climatology:
        self.decision_hour, self.offset_days = decision_hour, offset_days
        g = train.groupby(["month", "weekend"])["outcome"]
        self.p = ((g.sum() + 0.5) / (g.size() + 1.0)).to_dict()
        self.hours = HourDistribution(relative=False).fit(train)
        return self

    def prob(self, row: pd.Series) -> float:
        return float(self.p.get((int(row["month"]), bool(row["weekend"])), 0.0))


class ThresholdRule:
    """M1 (day-of only)."""

    def hour_scores(self, row: pd.Series) -> np.ndarray:
        scores = np.zeros(24)
        m = row["running_max"]
        for h, v in row["f_hourly"].items():
            if np.isfinite(v):
                scores[int(h)] = v / m if np.isfinite(m) and m > 0 else 2.0
        return scores


class ScenarioModel(_HourScores):
    """M2."""

    def fit(
        self,
        train: pd.DataFrame,
        decision_hour: int,
        offset_days: int,
        cutoff: pd.Timestamp,
        relative_hours: bool | None = None,
    ) -> ScenarioModel:
        self.decision_hour, self.offset_days = decision_hour, offset_days
        if relative_hours is None:
            relative_hours = offset_days == 0
        h = train.set_index("day").sort_index()
        calendar = pd.date_range(h.index.min(), cutoff - pd.Timedelta(days=1), freq="D")
        h = h[~h.index.duplicated()].reindex(calendar)
        f = h["f_ref"].to_numpy()
        today = np.log(h["t_act"].to_numpy() / f)
        full = h["t_day"]
        traj = np.full((len(h), MAX_LAG), np.nan)
        for j in range(1, MAX_LAG + 1):
            traj[:, j - 1] = np.log(full.shift(-j).to_numpy() / f)
        keep = np.isfinite(today)
        self.month = h.index.month.to_numpy()[keep]
        self.today = today[keep]
        self.traj = traj[keep]
        self.hours = HourDistribution(relative=relative_hours).fit(train)
        return self

    def prob(self, row: pd.Series) -> float:
        if not np.isfinite(row["f_ref"]) or row["f_ref"] <= 0:
            return float("nan")
        sel = self.month == int(row["month"])
        today, traj = self.today[sel], self.traj[sel]
        r = int(row["days_remaining"])
        if r:
            future = traj[:, :r]
            ok = np.isfinite(future).all(axis=1)
            today, rest = today[ok], future[ok].max(axis=1)
        else:
            rest = np.full(len(today), -np.inf)
        if len(today) == 0:
            return float("nan")
        m = row["running_max"]
        threshold = np.log(m / row["f_ref"]) if np.isfinite(m) else -np.inf
        return float(np.mean((today > threshold) & (today > rest)))

    def quantiles(self, row: pd.Series, qs: np.ndarray) -> np.ndarray:
        e = self.today[self.month == int(row["month"])]
        return np.asarray(row["f_ref"] * np.exp(np.quantile(e, qs)), dtype=float)
