from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpflex.events.catalog import month_statistics
from cpflex.events.uncertainty import (
    ProxyErrorModel,
    fit_nu,
    hourly_lag1,
    identification,
    phi_from_hourly_lag1,
)


@pytest.mark.parametrize("phi", [0.0, 0.3, 0.8, 0.97, 0.999])
def test_phi_roundtrip(phi):
    assert phi_from_hourly_lag1(hourly_lag1(phi)) == pytest.approx(phi, abs=1e-6)


def test_hourly_lag1_limits():
    assert hourly_lag1(0.0) == 0.0
    assert hourly_lag1(0.999999) == pytest.approx(1.0, abs=1e-4)


def test_simulated_error_scale_and_autocorrelation():
    model = ProxyErrorModel(rel_sd=0.002, phi=0.9, nu=np.inf, hourly_lag1=0.0, n_official=0)
    lhat = np.full(4000, 50_000.0)
    e = model.simulate(lhat, 400, np.random.default_rng(1))
    assert e.std() == pytest.approx(100.0, rel=0.03)
    r = np.corrcoef(e[:, :-1].ravel(), e[:, 1:].ravel())[0, 1]
    assert r == pytest.approx(0.9, abs=0.01)


def test_fit_nu_separates_tails():
    rng = np.random.default_rng(2)
    assert fit_nu(rng.standard_normal(4000)) >= 20
    t3 = rng.standard_t(3, 4000) / np.sqrt(3.0)
    assert fit_nu(t3) <= 5


def _model(sd: float) -> ProxyErrorModel:
    return ProxyErrorModel(rel_sd=sd, phi=0.5, nu=np.inf, hourly_lag1=0.0, n_official=0)


def test_identification_extremes():
    lhat = np.full(200, 1000.0)
    lhat[50:52] = 1100.0
    pos = np.arange(199)
    out = identification(lhat, pos, 2, 50, _model(0.001), n_draws=500, rng=np.random.default_rng(3))
    assert out["p_selected"] == 1.0
    lhat[150:152] = 1100.0
    out = identification(lhat, pos, 2, 50, _model(0.01), n_draws=4000, rng=np.random.default_rng(4))
    assert out["p_selected"] == pytest.approx(0.5, abs=0.06)


def test_month_statistics():
    starts = pd.date_range("2025-07-01 05:00", periods=96 * 10, freq="15min", tz="UTC")
    values = np.full(len(starts), 100.0)
    day_of = (starts.tz_convert("America/Chicago").day - 1).to_numpy()
    values += day_of  # day d has base 100 + d
    peak_i = 96 * 9 + 70  # on the tenth local day
    values[peak_i] = 200.0
    values[peak_i + 1] = 150.0  # overlapping window
    w = pd.DataFrame({"start_utc": starts, "value": values})
    st = month_statistics(w, k=2)
    assert st["value_mw"] == 200.0
    assert st["delta_any_mw"] == pytest.approx(50.0)
    assert st["delta_mw"] == pytest.approx(200.0 - 109.0)
    assert st["g2_mw"] == pytest.approx(200.0 - 108.0)
    assert st["near_3pct_days"] == 0
