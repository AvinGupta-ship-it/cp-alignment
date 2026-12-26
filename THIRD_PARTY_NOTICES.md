# Third-party notices

## Software dependencies

The packages depend on the following libraries, which are not redistributed in this repository
and are installed from the Python Package Index under their own licenses.

| Library | Used by | License |
|---|---|---|
| NumPy | cpalloc, cpflex, dcatlas | BSD-3-Clause (with bundled components under 0BSD, MIT, Zlib, CC0-1.0) |
| pandas | cpalloc, cpflex, dcatlas | BSD-3-Clause |
| PyArrow | cpalloc, cpflex, dcatlas | Apache-2.0 |
| pydantic | cpalloc, cpflex, dcatlas | MIT |
| PyYAML | cpalloc, cpflex | MIT |
| SciPy | cpflex | BSD-3-Clause |
| highspy (HiGHS) | cpflex | MIT |
| Requests | cpflex, dcatlas | Apache-2.0 |
| python-calamine | cpflex, dcatlas | MIT |
| openpyxl | cpflex | MIT |
| xlrd | cpflex | BSD |
| DuckDB | cpflex | MIT |
| Matplotlib | figure scripts, census release | Matplotlib License (PSF-based) |
| pyshp | figure scripts, census release | MIT |
| tabulate | census release | MIT |
| pytest, Hypothesis | tests | MIT; MPL-2.0 |
| MkDocs, Material for MkDocs, mkdocstrings | documentation site | BSD-2-Clause; MIT; ISC |
| Leaflet (loaded from a CDN by the census atlas page) | documentation site | BSD-2-Clause |
| Poppler `pdftotext` (external program) | dcatlas permit parser, E36 | GPL-2.0 or later (not linked; invoked as a program) |
| AERMOD, AERMET, BPIP-PRIME (compiled from EPA source by `build_aermod.sh`, not redistributed) | E28 | U.S. federal government work |

## Data

No raw data files are redistributed. The acquisition scripts download public files from their
publishers and record SHA-256 digests in `data/raw/MANIFEST.jsonl`.

| Publisher | Data | Terms |
|---|---|---|
| Electric Reliability Council of Texas (ERCOT) | 4CP calculations, fuel mix, load, prices, adders, forecasts, operations documents | ERCOT website terms of use |
| Public Utility Commission of Texas | Rule texts, orders, transmission charge matrices | Public records |
| U.S. Energy Information Administration | Hourly electric grid monitor (Form EIA-930) | U.S. federal government work |
| NOAA National Centers for Environmental Information | Hourly station observations (ISD, GHCNh) and IGRA soundings | U.S. federal government work |
| Texas Department of Licensing and Regulation | TABS project registrations (entity-level fields only) | Public records |
| Texas Commission on Environmental Quality | Point source emissions inventory; federal operating permit statements of basis and draft permits | Public records |
| U.S. Environmental Protection Agency | ICIS-Air; benefit-per-ton estimates; EASIUR marginal costs (ScienceHub record 10.23719/1503444); AP-42; SCRAM models and test cases | U.S. federal government work |
| InMAP project (Goodkind et al.) | ISRM marginal damages (Zenodo 10.5281/zenodo.3590127) | CC BY 4.0 |
| U.S. Census Bureau | Geocoder results; 2023 cartographic county boundaries | U.S. federal government work |
| PJM Interconnection | Summer coincident peak postings; Manual 19 | PJM website terms of use |
| CyrusOne | Published facility pages (known population) | Company website; entity-level facts only |
| OpenStreetMap contributors | Basemap tiles shown by the census atlas page | ODbL (attribution shown on the map) |

Derived tables under `results/`, the census inventory and its documentation-site copy are
computed from these sources and released under CC BY 4.0; the source records remain subject to
their publishers' terms.
