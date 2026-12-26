# cp-alignment

Open software, data and studies on how Texas allocates transmission cost to large loads and what
happens when the grid calls on data centers to give megawatts back.

Three Python packages are released together:

| Package | What it does |
|---|---|
| `cpalloc` | Clause-traceable coincident-peak billing: machine-readable rule specifications, peak selection (ERCOT 4CP and 12CP, PJM summer 5CP), determinants, minimum billing demands and revenue-reconciled allocation |
| `cpflex` | Flexible-load decisions under the 12CP reform, colocation campus response attribution, emergency event catalogs and deployment replays, regional damage models and AERMOD tooling, and the netting algebra of co-located load |
| `dcatlas` | A public-record census of data centers: acquisition with a manifest, parsers for Texas record systems, geocoding, entity resolution and multiple-systems coverage estimates |

The studies that use them, their prespecified hypotheses and every result file are in the
repository; the manuscripts are generated from those result files.

## Where to start

- [Installation](install.md)
- [Coincident-peak rules](guide/cpalloc.md), [facility response and emergencies](guide/cpflex.md)
  and the [census](guide/dcatlas.md)
- [Methods and validation](methods.md) and the [census atlas](atlas.md)
- [API reference](api/cpalloc.md) and the [API stability policy](stability.md)

## Citation

Cite the software through its Zenodo concept record,
[doi:10.5281/zenodo.25623599](https://doi.org/10.5281/zenodo.25623599), which resolves to the
latest version. Version 1.0.0 is
[doi:10.5281/zenodo.25650294](https://doi.org/10.5281/zenodo.25650294). `CITATION.cff` in the
repository holds the full metadata.

## Scope

All results are model-conditioned and built from public records. None describes the operation,
permit compliance or contracts of any company.
