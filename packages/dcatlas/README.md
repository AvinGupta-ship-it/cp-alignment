# dcatlas

`dcatlas` builds an open census of data centers from public records. It acquires records with
their provenance, parses them to entity-level rows, and (in later modules) links records that
describe the same facility and estimates what the combined sources miss.

## Sources

| Module | Source | Content |
|---|---|---|
| `dcatlas.sources.tabs` | Texas Department of Licensing and Regulation, Texas Architectural Barriers online system (TABS) | Registered construction projects: names, facility, address, county, dates, estimated cost, type of work, scope, square footage, owner entity, design firm |

## Provenance and personal data

Every response is written once to a raw store and recorded in a JSON-lines manifest with its URL,
request body for POST queries, HTTP status, content type, size, SHA-256 and retrieval time
(`dcatlas.rawstore.RawStore`).

Only entity-level fields are retained. Public detail pages also name individuals and list
telephone numbers; the parsers never read those fields into output rows, and the tests check
that synthetic personal values in a fixture do not reach the output.

## Classification

`dcatlas.sources.tabs.mentions_data_center` is a keyword classifier for project and facility
names and scope text. Its precision and recall are measured on a labeled sample before any count
derived from it is reported.

## License

BSD-3-Clause.
