"""Determinant shifted by net metering a co-located load against a host generator."""

import numpy as np

from cpflex.facility import netting_shift, rate_factor

load = np.full(96, 400.0)  # MW, one day at 15-minute resolution
host = np.where(np.arange(96) < 60, 450.0, 250.0)  # host output falls in the evening
windows = [np.array([50, 51]), np.array([70, 71])]  # two 30-minute peak windows
s = netting_shift(load, host, windows)
print(f"gross {s.gross:.0f} MW, net {s.net:.0f} MW, shifted {s.shifted:.0f} MW ({s.share:.0%})")
factor = rate_factor(76_695.0, s.shifted)  # ERCOT-wide determinant of 76,695 MW
print(f"revenue-neutral rate factor: {factor:.5f}")
assert abs(s.gross - s.net - s.shifted) < 1e-9
