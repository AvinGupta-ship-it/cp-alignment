"""End-to-end run of the decision pipeline on synthetic data.

Synthetic system demand and a noisy day-ahead forecast pass through the daily decision tables,
rolling-origin model fits, information staging and archetype simulations. The checks are
structural (shapes, probabilities in range, no information leakage, conservation of deferred
work and ledger identities); scientific results use the real data in the studies.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpalloc import load_cp, rules
from cpflex.aggregate.peaks import month_windows, recomputed_peak
from cpflex.aggregate.response import ResponseAwareInfo
from cpflex.decide.information import (
    build_information,
    combine,
    ercot_issued,
    month_peak_masks,
    slot_weights,
)
from cpflex.decide.simulate import (
    Archetype,
    RuleInfo,
    analysis_axis,
    facility_demand,
    month_ledgers,
    run_deferral,
    run_lost,
)
from cpflex.forecast.daily import DAY_OF, daily_table, windows_table
from cpflex.forecast.models import ScenarioModel

TZ = "America/Chicago"
YEARS = range(2019, 2023)
TEST_YEARS = range(2022, 2023)
RATE = 75_527.27


@pytest.fixture(scope="module")
def data() -> dict[str, object]:
    rng = np.random.default_rng(7)
    idx = pd.date_range(
        "2019-01-01 06:00", "2023-01-03 06:00", freq="15min", tz="UTC", inclusive="left"
    )
    local = idx.tz_convert(TZ)
    doy = local.day_of_year.to_numpy()
    hour = local.hour.to_numpy() + local.minute.to_numpy() / 60
    season = 12_000 * np.cos(2 * np.pi * (doy - 200) / 365) ** 2
    daily = 8_000 * np.sin(np.pi * np.clip(hour - 6, 0, 16) / 16)
    weather = np.repeat(rng.normal(0, 2_500, len(idx) // 96 + 1), 96)[: len(idx)]
    demand = pd.Series(45_000 + season + daily + weather + rng.normal(0, 300, len(idx)), index=idx)
    hourly = demand.resample("1h").mean()
    eia = pd.DataFrame(
        {"demand_forecast_mw": hourly * (1 + rng.normal(0, 0.02, len(hourly))), "demand_mw": hourly}
    )
    temps = pd.DataFrame(
        {"NCENT": 20 + 12 * np.cos(2 * np.pi * (hourly.index.day_of_year - 200) / 365)},
        index=hourly.index,
    )
    rule = load_cp(rules.bundled("ercot_12cp_2026.yaml"))
    return {"demand": demand, "eia": eia, "rule": rule, "weather": temps}


FITS: dict = {}  # type: ignore[type-arg]


@pytest.fixture(scope="module")
def staged(data: dict[str, object]) -> tuple[dict[str, pd.DataFrame], dict]:  # type: ignore[type-arg]
    rule = data["rule"]
    return build_information(
        data["demand"],  # type: ignore[arg-type]
        data["eia"],  # type: ignore[arg-type]
        {"12CP": (rule, 2)},  # type: ignore[dict-item]
        YEARS,
        TEST_YEARS,
        pd.Timestamp("2019-01-01"),
        (10,),
        fits_out=FITS,
    )


def test_tables_and_models(data: dict[str, object]) -> None:
    w = windows_table(data["demand"], data["rule"], YEARS)  # type: ignore[arg-type]
    assert w.groupby(["year", "month"])["is_month_peak"].sum().eq(1).all()
    t = daily_table(w, data["eia"], 2, DAY_OF)  # type: ignore[arg-type]
    assert t["outcome"].sum() >= 40 and t["f_ref"].notna().mean() > 0.95
    train = t[t["day"] < pd.Timestamp("2022-01-01")]
    m2 = ScenarioModel().fit(train, DAY_OF.hour, 0, pd.Timestamp("2022-01-01"))
    row = t[t["year"] == 2022].iloc[0]
    p = m2.prob(row)
    assert 0.0 <= p <= 1.0
    q = m2.quantiles(row, np.array([0.1, 0.5, 0.9]))
    assert np.all(np.diff(q) >= 0)
    scores = m2.hour_scores(row)
    assert scores.sum() == pytest.approx(p, abs=1e-9)
    slots = slot_weights(w, 2022)
    assert all(v.sum() == pytest.approx(1.0) for v in slots.values())
    masks = month_peak_masks(w, 2)
    assert all(mask.sum() == 2 for _, mask in masks.values())


def test_staging_frames(staged: tuple) -> None:  # type: ignore[type-arg]
    windows, st = staged
    of = st[("12CP", "day_of_0900")][2022]
    ah = st[("12CP", "day_ahead_1500")][2022]
    for frames in (of.frames, ah.frames):
        for f in frames.values():
            assert ((f.to_numpy() >= 0) & (f.to_numpy() <= 1 + 1e-9)).all()
    assert "TH-M1-10" in of.alerts and not ah.alerts
    q = combine(ah.frames["M2"], of.frames["M2"])
    assert q.shape[1] == 24


def test_simulations_and_ledgers(data: dict[str, object], staged: tuple) -> None:  # type: ignore[type-arg]
    windows, st = staged
    ax = analysis_axis(2022, "2023-01-01")
    dam = data["eia"]["demand_mw"] / 1000.0  # type: ignore[index]
    rt = data["demand"] / 1000.0  # type: ignore[operator]
    info = RuleInfo(
        "12CP", 2, 12, ax, windows["12CP"], st, dam, rt, RATE, "M2iso", (10,), TEST_YEARS
    )
    assert info.peak.sum() == 24 and len(info.month_slices) == 12
    rh = Archetype(
        "A2",
        "on_off",
        "NCENT",
        1.2,
        0.01,
        0.3,
        0.9,
        0.8,
        24,
        1.05,
        20.0,
        1_000.0,
        (200.0, 5_000.0),
        "rh",
    )
    l0 = facility_demand(rh, ax, data["weather"], 1)  # type: ignore[arg-type]
    assert l0.shape == (len(ax),) and 0 < l0.max() <= 1.0
    x, y, z, solves = run_deferral(rh, info, l0, exposed=False, perfect=False, v=rh.v)
    assert solves > 0 and (x >= -1e-9).all() and (x <= rh.flex_share * l0 + 1e-7).all()
    assert x.sum() == pytest.approx(y.sum() / rh.kappa + z.sum(), rel=1e-6, abs=1e-6)
    rows = month_ledgers(rh, info, l0, x, y, z, False, rh.v)
    assert len(rows) == 12 and all(r["has_peak"] for r in rows)
    xp, yp, zp, _ = run_deferral(rh, info, l0, exposed=True, perfect=True, v=rh.v)
    assert xp.sum() >= 0
    for policy in ("my", "th", "none"):
        arch = Archetype(
            "A1",
            "diurnal_mid",
            "NCENT",
            1.2,
            0.01,
            0.3,
            0.9,
            0.1,
            0,
            1.0,
            0.0,
            5_000.0,
            (1_000.0, 20_000.0),
            policy,
        )
        xl, _, zl, _ = run_lost(arch, info, l0, exposed=True, perfect=False, v=arch.v)
        assert np.array_equal(xl, zl)
        if policy == "none":
            assert xl.sum() == 0
    my = Archetype(
        "A1",
        "diurnal_mid",
        "NCENT",
        1.2,
        0.01,
        0.3,
        0.9,
        0.1,
        0,
        1.0,
        0.0,
        5_000.0,
        (1_000.0, 20_000.0),
        "my",
    )
    xpf, _, _, _ = run_lost(my, info, l0, exposed=False, perfect=True, v=1.0)
    assert xpf[info.peak].min() > 0


def test_ercot_issued_selects_the_decision_posting() -> None:
    f = pd.DataFrame(
        {
            "cut_local": ["2022-07-01 08:45", "2022-07-01 14:45"],
            "target_utc_start": pd.to_datetime(["2022-07-02 15:00", "2022-07-02 15:00"], utc=True),
            "forecast_mw": [70_000.0, 71_000.0],
            "post_utc": pd.to_datetime(["2022-07-01 13:50", "2022-07-01 19:50"], utc=True),
        }
    )
    out = ercot_issued(f, DAY_OF)
    assert len(out) == 1 and out["forecast_mw"].iloc[0] == 70_000.0


def test_response_aware_densities_match_public_at_zero(staged: tuple) -> None:  # type: ignore[type-arg]
    windows, st = staged
    # The axis must hold every window of each month for the running maximum to be defined.
    ax = analysis_axis(2022, "2023-01-02")
    dam = pd.Series(0.0, index=ax.floor("h").unique())
    rt = pd.Series(0.0, index=ax)
    info = RuleInfo(
        "12CP", 2, 12, ax, windows["12CP"], st, dam, rt, RATE, "M2iso", (10,), TEST_YEARS
    )
    w = windows["12CP"]
    mws = month_windows(w[w["year"].isin(list(TEST_YEARS))], ax, 2)
    assert len(mws) == 12
    ra = ResponseAwareInfo(
        2,
        12,
        ax,
        mws,
        {
            "day_ahead_1500": FITS[("12CP", "day_ahead_1500")],
            "day_of_0900": FITS[("12CP", "day_of_0900")],
        },
    )
    zero = ra.densities(np.zeros(len(ax)), RATE)
    assert np.abs(zero - info.pi_my).max() < 1e-6
    cut = np.where(info.pi_my > np.quantile(info.pi_my, 0.99), -2_000.0, 0.0)
    moved = ra.densities(cut, RATE)
    assert np.isfinite(moved).all() and (moved >= 0).all()
    i, v = recomputed_peak(mws[6], cut)
    assert v <= mws[6].value.max() + 1e-9
