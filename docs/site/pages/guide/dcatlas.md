# Public-record census with dcatlas

`dcatlas` assembles a census of data centers from public record systems. Every response is
written once to a raw store with a manifest line (URL, final URL, status, size, SHA-256 and
retrieval time), so every later step reads only stored files.

| Module | Purpose |
|---|---|
| `dcatlas.rawstore` | Raw store and manifest |
| `dcatlas.sources.tabs` | Texas Architectural Barriers project registrations (entity-level fields only) |
| `dcatlas.sources.tceq_psei`, `dcatlas.sources.icis_air`, `dcatlas.sources.tceq_fop` | TCEQ emissions inventory, EPA ICIS-Air and TCEQ federal operating permits |
| `dcatlas.sources.cyrusone` | A company's published facility pages (the known population used to measure recall) |
| `dcatlas.geocode`, `dcatlas.link` | Census geocoder batches, street normalization and distance clustering |
| `dcatlas.estimate` | Log-linear multiple-systems estimates with bootstrap intervals |

The released Texas inventory (version 1) links 507 records into 288 facilities, 204 of them
geocoded. Its recall on the known population is 0.85, so it is released as a documented partial
inventory; the coverage report travels with the data.
