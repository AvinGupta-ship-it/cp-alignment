# Public-Record Register: CyrusOne Texas Portfolio and the Thad Hill Co-location

Companion to `EXTENSION_MANUAL.md` (Components I and K). Each entry is a public fact about a named company or facility, with its source and verification status. Only entries with status `primary` or `secondary` may parameterize a model; `to-verify` entries are acquisition targets.

Rules (from `EXTENSION_MANUAL.md` §1.7): public information only; no information obtained through any relationship with a named company; no statement implying non-compliance, wrongdoing or intent; model results for named facilities are labeled as scenarios.

**Status labels.** `primary`: the company's, regulator's or counterparty's own document. `secondary`: trade press or databases reporting such a document. `to-verify`: recorded from a prior search; to be confirmed from the source named in the last column.

## 1. Thad Hill co-location

| ID | Fact | Source | Status |
|---|---|---|---|
| PR-01 | Calpine and CyrusOne announced on 30 July 2025 a 190 MW agreement to serve a new data center (DFW10) adjacent to Calpine's Thad Hill Energy Center in Bosque County, Texas. The first phase covers more than 190,000 sq ft and represents a $1.2 billion infrastructure investment. The campus was then under construction and expected to be operational by the fourth quarter of 2026 | Calpine release, https://www.calpine.com/?p=4605 ; Power Technology, https://www.power-technology.com/news/calpine-agreement-power-cyrusone-texas/ ; Modern Power Systems, https://www.modernpowersystems.com/news/thad-hill-energy-centre-laid-agreement-to-support-data-centre-development/ | primary and secondary |
| PR-02 | Calpine announced on 3 November 2025 the second phase of its 400 MW power supply agreement with CyrusOne, adding 210 MW | Calpine release, https://www.calpine.com/?p=4649 ; https://www.calpine.com/calpine-and-cyrusone-announce-phase-2-of-powered-land-agreement-to-support-hyperscale-data-center-at-thad-hill-energy-center-in-texas/ | primary |
| PR-03 | The first phase of DFW10 was reported at 144 MW | Data Center Dynamics, https://www.datacenterdynamics.com/en/news/cyrusone-signs-190mw-deal-with-calpine-energy-to-power-data-center-in-bosque-county-texas/ | secondary |
| PR-04 | Calpine stated that its ERCOT portfolio of roughly 9,000 MW, with its wholesale and retail platform, can deliver up to 400 MW to data centers in Bosque County. The arrangement is described as a "powered land" product | Power Engineering, https://www.power-eng.com/gas/calpine-lands-190-mw-agreement-for-new-hyperscale-data-center-in-texas/ ; Power Technology, https://www.power-technology.com/?p=393195 | secondary |
| PR-05 | Thad Hill Energy Center (EIA plant 55172; 557 Bosque County Rd 3610, Clifton, Bosque County; balancing authority ERCOT; operator Thad Hill Energy Center, LLC) has five operating natural-gas combined-cycle generators: GT-1 and GT-2 (154 MW nameplate each, 2000), GT-3 (154 MW, 2001), ST-4 (95 MW, 2001) and ST-5 (250 MW, 2010). Total nameplate 807 MW; summer capacity 763 MW; winter capacity 801 MW. The 250 MW figure in trade press (Power Engineering; Data Center Dynamics) matches the 2010 steam unit, not the plant | EIA-860 2025 annual release, files `2___Plant_Y2025.xlsx` and `3_1_Generator_Y2025.xlsx` (zip SHA-256 2b27929d26cc1da9ad6a530da1cac6718cd8496098ee560c4d47cfffd96d08ba), https://www.eia.gov/electricity/data/eia860/ | primary |
| PR-06 | FERC approved Constellation Energy's acquisition of Calpine | Power Engineering (same article) | secondary |
| PR-07 | Whether the Thad Hill arrangement is a net-metering arrangement under 16 TAC §25.205 or a grid-served supply contract | PUCT filings (DS-45); ERCOT co-location reports (DS-37) | to-verify. Until resolved, Component O treats the case as a counterfactual design evaluated under each netting interpretation |
| PR-08 | ERCOT resource names of the Thad Hill units | ERCOT resource registration and 60-day SCED disclosures (DS-34) | to-verify |

## 2. CyrusOne Texas facilities and disclosures

| ID | Fact | Source | Status |
|---|---|---|---|
| PR-09 | CyrusOne owns and operates the SAT2 SAT3 SAT4 data center at 9554 Westover Hills Blvd, San Antonio, Bexar County, Texas. The facility uses emergency generators for backup power and holds a federal operating permit | TCEQ statement of basis 38610, https://www.tceq.texas.gov/assets/public/permitting/air/publicnotice/38610sob.pdf | primary |
| PR-10 | CyrusOne is headquartered in Dallas and owned by funds managed by KKR and Global Infrastructure Partners | CyrusOne public pages (DS-44) | to-verify |
| PR-11 | CyrusOne's Texas facilities are on campuses in Austin, Dallas–Fort Worth, Houston and San Antonio, with announced projects in Castroville, Clifton (Bosque County) and Fairfield | CyrusOne public facility pages (DS-44) | to-verify |
| PR-12 | Facility-level facts recorded from prior searches: DFW1 in Carrollton; AUS2 and AUS3 on Metropolis Drive, Austin; Houston West III; DFW7 and DFW8 in Fort Worth; DFW10, DFW11 and DFW17 in Bosque County | CyrusOne public facility pages and press releases (DS-44) | to-verify, facility by facility, with addresses and any published capacities |
| PR-13 | CyrusOne's 2026 sustainability reporting describes air-based cooling as its standard design and reports the carbon-free share of its 2025 electricity use | CyrusOne sustainability report (DS-44) | to-verify |
| PR-14 | CyrusOne construction projects appear in TDLR Texas Architectural Barriers registrations | TDLR TABS project search (DS-30) | to-verify |
| PR-15 | Engine counts, ratings and certification tiers at each CyrusOne Texas facility | TCEQ authorizations and federal operating permit documents (DS-31, DS-32) | to-verify, facility by facility |
