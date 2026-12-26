# Installation

The packages need Python 3.11 or newer.

```bash
git clone https://github.com/AvinGupta-ship-it/cp-alignment
cd cp-alignment
python -m venv .venv && . .venv/bin/activate
pip install -e packages/cpalloc -e packages/cpflex -e packages/dcatlas
```

`cpalloc` depends only on NumPy, pandas, pyarrow, pydantic and PyYAML and can be installed alone.
`cpflex` adds SciPy and HiGHS (through `highspy`) for the decision and allocation programs.

The permit parser in `dcatlas.sources.tceq_fop` and the PJM portability study call Poppler's
`pdftotext` program.

The near-field study compiles EPA's AERMOD, AERMET and BPIP-PRIME from their Fortran sources
with `gfortran` (`studies/txdc/build_aermod.sh`); nothing else in the packages needs a compiler.

Tests:

```bash
pip install pytest hypothesis
python -m pytest packages
```
