# Third-party notices

## Software dependencies

The packages depend on the following libraries, which are not redistributed in this repository
and are installed from the Python Package Index under their own licenses.

| Library | Used by | License |
|---|---|---|
| NumPy | cpalloc, cpflex | BSD-3-Clause (with bundled components under 0BSD, MIT, Zlib, CC0-1.0) |
| pandas | cpalloc, cpflex | BSD-3-Clause |
| PyArrow | cpalloc, cpflex | Apache-2.0 |
| pydantic | cpalloc, cpflex | MIT |
| PyYAML | cpalloc, cpflex | MIT |
| SciPy | cpflex | BSD-3-Clause |
| highspy (HiGHS) | cpflex | MIT |
| Requests | cpflex | Apache-2.0 |
| python-calamine | cpflex | MIT |
| openpyxl | cpflex | MIT |
| xlrd | cpflex | BSD |
| DuckDB | cpflex | MIT |
| Matplotlib | figure scripts | Matplotlib License (PSF-based) |
| pytest, Hypothesis | tests | MIT; MPL-2.0 |

## Data

No raw data files are redistributed. The acquisition scripts download public files from their
publishers and record SHA-256 digests in `data/raw/MANIFEST.jsonl`.

| Publisher | Data | Terms |
|---|---|---|
| Electric Reliability Council of Texas (ERCOT) | 4CP calculations, fuel mix, load, prices, adders, forecasts, operations documents | ERCOT website terms of use |
| Public Utility Commission of Texas | Rule texts, orders, transmission charge matrices | Public records |
| U.S. Energy Information Administration | Hourly electric grid monitor (Form EIA-930) | U.S. federal government work |
| NOAA National Centers for Environmental Information | Hourly station observations | U.S. federal government work |

Derived tables under `results/` are computed from these sources.
