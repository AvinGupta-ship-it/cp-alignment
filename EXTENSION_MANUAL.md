# Extension Manual

## Giving Back the Megawatts: Facility-Side Flexibility, Emergency Curtailment and Air-Quality Externalities of Colocation Data Centers under Texas's Large-Load Regime, with a Public-Record Digital Twin of CyrusOne's Texas Portfolio

| Field | Value |
|---|---|
| Document | `EXTENSION_MANUAL.md`, version 1.0.0 |
| Principal investigator | Avin Gupta |
| Parent program | `RESEARCH_MANUAL.md` (cp-alignment, release 0.1.0, concept DOI 10.5281/zenodo.25623599) |
| Software | `cpalloc` 1.0.0 and `cpflex` 1.0.0 (extended), `dcatlas` 1.0.0 (new) |
| Regulatory vintage cutoff | Documents filed or published on or before 25 December 2026 |
| Status of this document | Authoritative specification of the extension. It reports no empirical results. Every quantity below is a verified published value with its source, a value marked for verification, or a prespecified estimand. |

### Linked specifications

The extension adds four specification files and amends two existing ones. Each is a deliverable of the component named.

| File | Content | Produced by |
|---|---|---|
| `docs/specs/LARGE_LOAD_REGISTER.md` | Instrument register: statute, rule, order, notice and permit provisions governing large-load curtailment, backup generation, co-location and emergency-engine operation in Texas, each with source, status and model consequence | Component I |
| `docs/specs/PUBLIC_RECORD_REGISTER.md` | Public facts about CyrusOne's Texas portfolio and the Thad Hill co-location, each with source, retrieval date and verification status | Components I and K |
| `docs/specs/EXTENSION_FRAMEWORK.md` | Notation, response attribution, instrument–resource map, damage-adjusted reliability value, netting algebra, propositions P10–P14 with proofs | Components K, M, N, O |
| `docs/specs/EXTENSION_EXPERIMENTS.md` | Prespecified experiments E19–E36 with variables, partitions, decision criteria and required outputs | All components |
| `docs/specs/DATA_CONTRACTS.md` (amended) | Data sources DS-30 to DS-47, new record schemas, provenance classes | Component J |
| `docs/specs/LITERATURE_AND_BENCHMARKS.md` (amended) | Literature map and benchmark register for the extension | Component P |

---

## 1. Program identity

### 1.1 Title and software names

**Extension title.** Giving back the megawatts: facility-side flexibility, emergency curtailment and air-quality externalities of colocation data centers under Texas's large-load regime.

**Principal manuscript working title.** *Giving back the megawatts: who supplies a data center's flexibility when the Texas grid calls, and at what air-quality cost.*

**Software.**

- `cpalloc` 1.0.0 gains rule specifications for co-located load under alternative netting interpretations and one non-ERCOT coincident-peak rule (PJM or Ontario, with verified clauses), and freezes its public API.
- `cpflex` 1.0.0 gains three subpackages: `cpflex.facility` (physics-based model of a colocation campus: IT load, cooling, UPS, battery storage, thermal storage, backup and co-located generation), `cpflex.emergency` (ERCOT emergency-event catalog, shortfall reconstruction and deployment-rule replay), and `cpflex.externality` (engine emissions, regional health damages through reduced-complexity air-quality models, near-field NO₂ screening). Its public API is frozen.
- `dcatlas` 1.0.0 (new) builds an open census of Texas data centers from public records: acquisition, parsing, entity resolution, geocoding, multiple-systems estimation of coverage, and export of a versioned dataset. It depends on pandas, PyArrow, pydantic and splink, not on `cpalloc` or `cpflex`.

**Naming checks (performed against the research vintage).** The PyPI simple index returned HTTP 404 (no registered project) for `dcatlas`. A GitHub repository search for `dcatlas` returned one repository (`DcAtlas/DcAtlas`, described as configuration files for a GitHub profile, unrelated). Names considered and rejected: `dccensus` (available, but "census" suggests an official statistical product), `colocflex` (narrower than the package's scope). The release workflow re-runs the checks and records them in the release manifest.

### 1.2 Abstract

Texas has made the flexibility of large loads a legal obligation as well as a market product. Senate Bill 6 (89th Legislature, 2025) requires new large loads to disclose on-site backup generation and lets ERCOT, after it has deployed all available market services, direct those with backup able to serve at least half their demand to deploy it or curtail. The same statute requires co-located loads in net-metering arrangements with existing generators to be curtailable in emergencies. In January 2026 the U.S. Department of Energy authorized ERCOT, under Federal Power Act section 202(c), to direct customer-owned backup generators during Winter Storm Fern, even beyond federal permit limits. Large-load developers who answered ERCOT's December 2026 survey reported about 93 GW of planned backup generation, 71 GW of it diesel, and ERCOT found that 118 of 243 planned large loads would meet the SB6 backup threshold. For a colocation data center, the meter holder who receives these instructions (the operator) does not control the computing workload, which belongs to its tenants. What the operator does control is cooling, uninterruptible power supplies, batteries, thermal storage and engines. This extension asks which physical resource actually supplies the megawatts when a colocation data center "curtails", who controls and pays for it, what it buys in reliability, and what it costs in air quality. It does so for every Texas data center that public records can identify, and in depth for a public-record digital twin of CyrusOne's Texas portfolio. That portfolio is a fully disclosed set of facilities in three ozone nonattainment areas and several attainment counties. It includes the 400 MW Thad Hill campus, co-located with a generator whose unit-level output is public. The program introduces a response-attribution identity and a substitution share σ, the fraction of grid-visible curtailment that is generation moved behind the meter. It also introduces an instrument–resource map, a damage-adjusted reliability value, and a netting algebra for co-located load under 12CP, together with an open census validated against a known population. The program implements all of these in three open-source packages released as version 1.0.0. A preliminary analytical result motivates the design. Batteries, uninterruptible power supplies and thermal storage hold a bounded amount of energy, so for any instruction lasting longer than that energy divided by the curtailed power, σ approaches one unless tenants reduce computing (Proposition P10). All results are model-conditioned. None describes the actual operations, permits compliance or contracts of any named company.

### 1.3 Central research question

> When the Texas grid instructs, prices or pays a colocation data center to reduce its demand, which resources supply the reduction, who controls and bears their cost, what reliability do they deliver, and what air-quality damages do they cause, under the instruments now in force (SB6 deploy-or-curtail and co-location curtailment, DOE 202(c) emergency orders, 12CP and the large-load minimum billing demand) and under alternative deployment and allocation rules?

Subsidiary questions, each mapped to hypotheses in §4:

- **Q9 (census).** How completely can public records identify Texas data centers, their locations, sizes and generator fleets, and how well does each record system recall a known population?
- **Q10 (backup prevalence).** What fraction of identified data centers hold permitted backup generation able to serve at least half of their load, the SB6 threshold?
- **Q11 (attribution).** For a colocation campus, what share of operator-controllable curtailment comes from combustion, by event duration and outdoor temperature?
- **Q12 (damages against value).** What are the health damages per MWh of backup deployment, by location, season and hour, compared with the value of lost load and with contemporaneous prices?
- **Q13 (near field).** Can simultaneous deployment of a large campus's engine fleet produce 1-hour NO₂ concentrations above the national standard beyond its fence line?
- **Q14 (co-location).** How do alternative netting interpretations for co-located load change 12CP determinants and shift transmission cost to other customers, given the host generator's actual output at coincident-peak windows?
- **Q15 (deployment design).** Which deployment orderings deliver the same reliability contribution at lower damages?
- **Q16 (tariff interaction).** How do 4CP, 12CP and the large-load minimum billing demand change the private incentive to self-generate at coincident peaks, and therefore emissions?

### 1.4 Principal contribution under investigation

The extension investigates a general claim. **A large load's grid flexibility is a bundle of physically distinct resources, each held by a different party and governed by a different instrument. The social value of an instruction to curtail depends on which resource responds. When the party receiving the instruction controls only stored energy and combustion, the response to any instruction longer than the stored energy can cover is, to first order, generation moved behind the meter. Its reliability value is then real, but it is bought with local emissions whose damages depend on place, season and engine technology.** Texas's 2025–2026 instruments make this concrete. They direct curtailment at the meter holder, count backup deployment toward reliability, and sit alongside a cost-allocation reform that changes the incentive to self-generate at system peaks.

Concrete contributions, each with its own evidence standard:

1. **Analytical.** Response attribution and the substitution share σ. A bound on non-combustion flexibility (P10). The effect of the LLMBD on CP-motivated self-generation under gross and net metering (P11). The dilution of that incentive under 12CP (P12). Netting algebra for co-located load (P13). Optimality and limits of damage-weighted deployment (P14).
2. **Data.** An open, versioned census of Texas data centers from public records. It is validated against a known population (CyrusOne's published Texas facilities) and carries a multiple-systems estimate of what it misses.
3. **Engineering.** A physics-based, public-record digital twin of colocation campuses that yields flexibility envelopes by resource, duration and outdoor temperature.
4. **Reliability and health.** A replay of ERCOT emergency and near-emergency events, 2011–2026, with fleet-scale backup deployment under alternative rules. It is paired with regional health damages from an ensemble of reduced-complexity models and near-field NO₂ screening.
5. **Allocation.** Revenue-reconciled cost shifts from co-located load under 12CP, computed from the host generator's historical unit-level output.
6. **Software and release.** Version 1.0.0 of three packages with frozen APIs, a documentation site, cross-platform continuous integration and a deposited dataset.

### 1.5 Relationship to the parent program

The parent program established the transmission-allocation side: the 12CP and LLMBD rules as implemented clauses, the event catalog, the stress indicators, the incentive density, the archetypes and Proposition P2 (the 12CP term of the LLMBD never binds for a new interconnection at 15-minute or rolling 30-minute NCP metering). The extension reuses all of them without change:

- `cpalloc` computes the determinants and charges in Components N and O.
- The event catalog and the emergency-operations indicator S_emerg (parent Component B) seed the emergency-event catalog (Component L).
- The incentive density π and the information-attainability results (parent Components A and C) give the CP value of self-generation in Component N.
- P2 is the starting point of P11.

What the extension adds is the facility side, which the parent program treated as a single curtailable demand. It adds the party structure of colocation, the operational instruments of SB6 and DOE 202(c), and the air-quality consequences of the resource that responds.

### 1.6 Why CyrusOne

CyrusOne is a Dallas-headquartered data center developer and operator. Its Texas facilities are described on its public website and in its sustainability reporting, which makes it unusually well documented in public records. Every element used here is public and is recorded with its source in `PUBLIC_RECORD_REGISTER.md`. The program uses the portfolio for four scientific purposes, none of which depends on CyrusOne's cooperation or on non-public information:

1. **Known-population validation.** A company-published facility list with addresses is a ground-truth subpopulation against which the recall of each public record system (construction registrations, air authorizations, emissions inventories, utility and grid filings) can be measured. That recall calibrates the census's estimate of what it misses (Component J).
2. **Permit-record parameterization.** TCEQ publishes statements of basis for federal operating permits held by data centers. These include one for CyrusOne's SAT2, SAT3 and SAT4 facility at 9554 Westover Hills Boulevard, San Antonio, Bexar County, whose sources include emergency backup generators. Where such documents list engines, ratings and certification tiers, the digital twin uses them. Where they do not, it uses envelopes (Component K).
3. **A natural geographic contrast.** The public portfolio includes sites in the Dallas–Fort Worth, Houston–Galveston–Brazoria and San Antonio ozone nonattainment areas. It also includes sites in counties outside them (Travis, and the announced Bosque, Medina and Freestone County projects). The same operator, building type and engine class can therefore be evaluated under very different marginal damages. County assignments are verified by geocoding.
4. **A co-location case with public generator data.** CyrusOne and Calpine announced a power agreement for a data center campus adjacent to Calpine's Thad Hill Energy Center in Bosque County. The first phase was 190 MW, announced 30 July 2025, and a second phase of 210 MW, announced 3 November 2025, brought it to 400 MW. ERCOT's 60-day disclosure reports give unit-level output for ERCOT generators, so the host plant's historical output at coincident-peak windows can be measured (Component O). EIA-860 lists Thad Hill (plant 55172) as five combined-cycle generators totaling 807 MW nameplate and 763 MW summer capacity; the 250 MW figure in trade press matches the steam unit added in 2010.

Results for named facilities are modeled scenarios built from public inputs. They do not describe how any facility is operated, contracted or permitted, and they make no compliance determination.

### 1.7 Independence and public-record use

- The program uses only information that anyone can obtain from public sources. No information obtained through any professional, educational or personal relationship with a company named in this program is used, cited or relied on, even if it is also public, unless it is independently retrieved from a public source and recorded in a register.
- The program implies no affiliation with, endorsement by, data access from or collaboration with CyrusOne, Calpine, Constellation, ERCOT, the PUCT, TCEQ, any university or any other organization. No correspondence is sent to any of them.
- Competing-interest and other venue declarations are prepared from each venue's current rules and the researcher's circumstances, as items for his confirmation, and are attested only by him.
- Statements about named companies are limited to verifiable public facts with sources. Counterfactuals are labeled as model scenarios. Language implying wrongdoing, non-compliance or intent is excluded, and a text check enforces this in all documents (§13).

### 1.8 Relationship to existing research and verified knowledge gap

- **Health burden of data centers.** Han, Wu, Li, Wierman and Ren (arXiv:2412.06288, *The Unpaid Toll*) estimate public health costs of data center electricity use and backup generators in the United States, with emphasis on Virginia. They do not model grid-directed deployment, colocation party structure, Texas instruments or near-field concentrations.
- **Colocation demand response.** A line of work by Ren, Islam, Wierman and coauthors studies incentive mechanisms that pay colocation tenants to reduce IT load during demand response. Examples are Ren and Islam (ICAC 2014), Ahmed, Islam and Ren (ICCAD 2015), Tran et al. (*IEEE JSAC* 2015), Chen, Ren, Ren and Wierman (arXiv:1504.07308) and Sun, Wu, Li and Ren (*IEEE JSAC* 2016). It establishes the split-incentive problem but treats the operator's own resources (engines, storage, cooling) and their externalities as outside scope or as costless.
- **Reduced-complexity air-quality models.** Gilmore et al. (*Environmental Research Letters* 14:074016, 2019) compare county-level marginal social costs from AP2, EASIUR and InMAP. They find that substituting these models for full chemical transport models loses only modest fidelity for policy comparisons. InMAP is described in Tessum, Hill and Marshall (*PLOS ONE* 12(4):e0176131, 2017). EASIUR provides CAMx-derived marginal social costs per metric ton by location and season (Carnegie Mellon University, public website).
- **ERCOT's own assessment.** ERCOT's December 2026 report tabulates developer-reported on-site generation for planned facilities and counts the planned large loads that would meet the SB6 backup threshold (118 of 243). It explicitly leaves the permitting status of pre-shed directives to regulators. It does not cover existing facilities, attribute curtailment to resources, replay emergencies or estimate emissions and damages. The extension takes its tabulations as a benchmark for the planned fleet (Component J) and extends the analysis to the existing, permitted fleet.
- **Backup generators and air permits.** Legal commentary (Jansma, ABA *Natural Resources & Environment*, Fall 2026) describes the conflict between emergency-engine operating limits and grid calls on backup generation. Reporting by Floodlight and the Texas Tribune counted at least 38 Texas data centers with minor-source permits since 2024, covering more than 2,100 diesel generators.

**Qualified knowledge gap.** No verified study (i) attributes grid-visible data center curtailment to the physical resources that supply it, by controlling party, (ii) replays a grid's actual emergency history with fleet-scale backup deployment under the instruments that now authorize it, (iii) pairs that replay with regional and near-field air-quality consequences by place and season, (iv) builds a public-record census validated against a known population, and (v) links these to coincident-peak allocation and co-location netting. The gap claim covers the combination; each element has antecedents. It is re-verified by structured search before submission (Component P).

---

## 2. Scientific case

### 2.1 Verified institutional setting

Status labels: **primary** (read in the issuing body's own document), **secondary** (read in a reliable report of the document; the primary text is read in Component I before any confirmatory use), **to verify**.

| Element | Provision or fact | Source and status |
|---|---|---|
| Backup-generation disclosure | Large load customers subject to the interconnection standards must disclose on-site backup generating facilities. These are defined as generation not capable of exporting energy to the ERCOT grid that, in aggregate, can serve at least 50 % of on-site demand | SB 6 enrolled text, PURA §37.0561(c), (e); primary |
| Deploy-or-curtail | ERCOT sets a threshold before or during an energy emergency alert at which it may give notice. After deploying all available market services except frequency-responsive services, it may direct the utility to require such customers to deploy backup or curtail. The deployment is treated as firm load shed when calculating price adjustments. The subsection does not authorize or require a violation of any emissions limitation in state or federal law | SB 6 enrolled text, PURA §37.0561(e); primary |
| Applicability | §37.0561(e) reaches interconnected large loads subject to the §37.0561(c) standards (new or expanded single-site interconnections above 75 MW); §25.194 applies to customers not energized as of 8 October 2026. The 31 December 2025 date in SB 6 belongs to §39.170(a), firm-load-shed curtailment protocols for new transmission-voltage load | SB 6 enrolled text; primary |
| Interim BSCL plan | ERCOT Market Notice M-A122226-01 (22 December 2026), *Interim Backup-Supported Curtailable Loads (BSCL) Curtailment Plan*. ERCOT states it has not yet identified any large load customer that meets the backup criteria under §37.0561(e) | ERCOT notice; primary |
| Curtailment implementation | ERCOT workshop on 6 October 2026 on deployment mechanics, registration and draft revision requests (NPRR, NOGRR, PGRR) for curtailment under PURA §39.169 (net metering) and §37.0561(e) (backup generation). A Large Load Curtailment Manager went live in a first version for co-located net-metered loads | ERCOT Market Notice M-A090226-01; *ERCOT Monthly*, June 2026; primary |
| Net metering with existing generation | 16 TAC §25.205, *Net Metering Arrangements Involving a Large Load Customer Co-Located with an Existing Generation Resource*, adopted under Project No. 58479 (Texas Register, 10 April 2026) | Texas Register; primary |
| First net-metering order | PUCT order of 24 July 2026 (Ensign/Crusoe with GOODNIT1) imposed curtailment conditions. It barred the co-located arrangement from paid ERCOT demand response, ancillary services, Emergency Response Service and TDSP load-management programs | White & Case summary; secondary |
| Interconnection standards | 16 TAC §25.194, adopted 18 September 2026 under Project No. 58481. Applies to new or expanded single-site interconnections ≥ 75 MW. Contracted peak demand is defined as total NCP demand requested at a single site. Flat study fee of $100,000 | Adoption order (Reed Smith copy) and Utility Dive; primary for definitions, secondary for fee |
| Large-load forecasting | 16 TAC §25.370, adopted February 2026 (Project No. 58480) | PUCT summary; secondary |
| Demand management service | Proposed 16 TAC §25.521, Large Load Demand Management Service, Project No. 58482, published 14 August 2026. Adoption not verified as of the cutoff | Texas Register; primary (proposal) |
| DOE emergency orders | Order No. 202-26-01 (24 January 2026), amended as 202-26-01A (25 January 2026). They authorized ERCOT to direct certain customer-owned backup generators after deploying all available market services other than frequency-responsive services, before or during EEA3, including operation beyond federal environmental permit limits, through 27 January 2026. Order No. 202-26-04 concerned identified generating units | ERCOT DOE 202(c) page; DOE documents; primary |
| National backup estimate | DOE estimated more than 35 GW of unused backup generation nationwide | DOE press release, 24 January 2026; primary |
| ERCOT survey | 429 of 465 data center facilities responded; 332 report on-site generation or storage. About 185 GW of on-site nameplate capacity, of which about 93 GW is on-site backup and about 60 GW on-site primary generation. Diesel accounts for 71 GW, all classified as backup; batteries total 51 GW with average duration 1.8 h. Data are developer-reported plans as of October 2026, not independently verified by ERCOT | ERCOT *Data Center State and Community Impact Report*, 10 December 2026, executive summary and §B.3; primary |
| SB6 threshold among planned loads | 118 of 243 Large Loads (about 66 GW of requested grid demand) report enough grid-isolated on-site generation, mostly diesel, to serve at least half of their 2032 gross peak demand; for 87 of them, diesel alone meets the threshold. Facilities representing more than 100 GW of requested grid demand report no material diesel backup | Same report, §B.4; primary |
| Planned diesel operation | Of 182 diesel entries reporting expected run hours, 159 plan 100 h a year or less (median 50 h). Typical on-site fuel storage is 12 to 48 h | Same report, §B.4; primary |
| Open permitting question | ERCOT states that whether an ERCOT directive issued before firm load shed counts as an emergency for permitting purposes is a question for TCEQ and federal regulators, not addressed in its survey. It also states that SB6 does not authorize or require the violation of any emissions limitation, and that the DOE order used during Winter Storm Fern required compliance with environmental requirements except to the extent necessary to follow an ERCOT directive | Same report, §B.4; primary (ERCOT's reading; statute and order texts read in Component I) |
| Backup in network models | Sites whose only generation is non-synchronous backup are treated as load-only sites, not private use networks; backup generation is not in ERCOT network models | ERCOT Large Load Working Group material as presented to the National Academies; secondary |
| Engine authorizations | Data center backup engines are authorized in Texas mainly under Permit by Rule 30 TAC §106.511 and the Standard Permit for Electric Generating Units; larger sites also hold federal operating permits | TCEQ statements of basis (e.g., permits 38509, 38610); Public Citizen summary; primary and secondary |
| Example permit record | Federal operating permit statement of basis for a San Antonio data center campus lists 73 Tier 2-certified diesel emergency generators under PBR §106.511 | TCEQ document 38509; primary |
| Federal engine rule | 40 CFR 63 Subpart ZZZZ (RICE NESHAP). The 10 August 2022 amendments (87 FR 48603) removed §63.6640(f)(2)(ii)–(iii) on emergency demand response after the 2015 court vacatur | TCEQ proposal text, Rule Project 2026-021-113-AI; primary |
| Open state rulemaking | TCEQ Rule Project No. 2026-021-113-AI proposes to amend 30 TAC §113.1090 to incorporate Subpart ZZZZ as amended through 30 August 2024 (89 FR 70505). Comment period 4 December 2026 to 11:59 p.m. on 7 January 2027; hybrid hearing 6 January 2027, 2:00 p.m.; eComments at tceq.commentinput.com | TCEQ proposal and rules page; primary |
| EPA interpretation | EPA letter of 1 May 2025 on emergency-engine operation during grid emergencies (EEA conditions) | Prior search; to verify (primary letter) |
| Ozone classification | DFW (Collin, Dallas, Denton, Ellis, Johnson, Kaufman, Parker, Tarrant, Wise), HGB and San Antonio (Bexar) were reclassified Serious for the 2015 ozone NAAQS (89 FR 51829, 2024), with attainment dates of 3 August 2027 (DFW, HGB) and 24 September 2027 (San Antonio). DFW and HGB are Severe for the 2008 NAAQS. EPA announced reconsideration of Texas classifications in 2025 | EPA news releases and Federal Register; primary; reconsideration outcome to verify |
| State permit pause | Governor's letter of 21 September 2026 to TCEQ directing a pause on data center air permits pending ERCOT's audit | White & Case citation of the letter; secondary |

### 2.2 Economics

Three economic facts organize the extension.

- **The instruments target the meter, not the resource.** SB6 instructions, DOE orders, coincident-peak charges and the LLMBD all act on the demand measured at the grid interface. A reduction there can come from less computing (tenant IT), less cooling, discharge of stored energy, or on-site generation. The grid sees the same megawatts. Society does not, because the resources differ in cost, duration and emissions.
- **Colocation divides control.** The operator holds the interconnection, the tariff and the obligation. Tenants hold the workload and usually service-level agreements that make IT curtailment costly or contractually unavailable. The operator's cheapest compliance path is therefore the resources it controls. Incentive payments to tenants (the colocation demand-response literature) are one remedy. The extension quantifies how much flexibility exists without them.
- **Emissions are an external cost borne locally.** Health damages from engine NOₓ and PM₂.₅ fall on downwind populations and are not priced in the instruments. The reliability value of avoided load shed is large, and the value of lost load is far above typical damages per MWh. Deployment ahead of or in place of load shed is a different matter. Its value is the avoided risk of shed, not the shed itself, and the comparison is genuinely open. Transfers (who pays transmission cost) are kept separate from resource costs (fuel, wear, damages), following the parent program's accounting boundary.

### 2.3 Engineering

A colocation campus draws P_fac = P_IT + P_cool + P_loss. Mission-critical designs carry redundant utility feeds, UPS systems that bridge the seconds to minutes until engines start, and engine-generators sized with redundancy (N+1, 2N or distributed variants) to carry the critical load for the duration of on-site fuel. Engines start in seconds. Air-cooled facilities, which CyrusOne's 2026 sustainability reporting describes as its standard, use chillers or direct-expansion units whose efficiency falls with outdoor dry-bulb temperature. Raising supply-air temperature or coasting on thermal mass can shed cooling power for minutes to tens of minutes, limited by IT inlet-temperature envelopes. Battery storage of hours' duration is rare in existing facilities but appears in plans; the ERCOT survey reports an average of 1.8 h. Engine emissions per kWh depend strongly on certification tier, load fraction and aftertreatment. The extension takes engine counts, ratings and tiers from permit records where they exist and uses explicit envelopes where they do not.

### 2.4 Atmospheric science and health

Diesel engines emit NOₓ, primary PM₂.₅, CO and hydrocarbons. NOₓ forms ozone (summer, daytime, NOₓ- or VOC-limited depending on place) and secondary nitrate PM₂.₅ (favored in cold seasons). The damage per ton therefore depends on location, season and hour. Winter storm emergencies and summer evening net-load emergencies occur under very different chemistry and meteorology. Reduced-complexity models give marginal damages per ton by location and season at a small fraction of chemical-transport-model cost: EASIUR, with seasonal values for PM₂.₅ pathways, InMAP with its source–receptor matrix, and AP-family models, which also treat ozone pathways (to verify for each model). Near-source, a dense array of engines with short stacks can produce high short-term NO₂ at the fence line. That is the quantity the 1-hour NO₂ NAAQS (100 ppb) protects and that individual permits evaluate one site at a time. Simultaneous, fleet-wide emergency operation is a scenario that unit-by-unit permitting does not usually model.

### 2.5 Why the question is unresolved, what would count as a field-shaping result, and claim boundaries

Policy has moved faster than measurement. The instruments that make backup generation a grid resource were adopted between 2025 and 2026. ERCOT reports it has not yet identified a qualifying load, and no public study has attributed grid-visible curtailment to the resources behind it. A field-shaping result would be a general statement of the following form, demonstrated with Texas's full public record. *When curtailment instructions act on a meter whose holder controls only stored energy and combustion, the substitution share σ is bounded below by quantities computable from public engineering parameters. The net social value of directed curtailment is then governed by the ratio of local marginal damages to the value of the reliability risk avoided. This ratio varies by an identifiable factor across seasons, places and engine technologies, and simple deployment rules capture most of the gain.*

**Claim boundaries.** Results are conditional on public records, engineering envelopes and model chemistry. They do not describe the operations, contracts, permit compliance or intentions of any company. They do not estimate the effect of any instrument on observed behavior, since post-adoption deployment data do not exist. Near-field concentrations are screening or regulatory-model estimates, not measurements. Health damages are model estimates with stated valuation choices. Reliability contributions are counterfactual replays against reconstructed shortfalls.

---

## 3. Theoretical framework

Full definitions, proofs and numerical verifications are in `EXTENSION_FRAMEWORK.md` (EF §x).

### 3.1 Notation

| Symbol | Meaning | Units |
|---|---|---|
| L_t | Grid-visible demand of a site at interval t | MW |
| P_IT,t, P_cool,t, P_loss,t | IT, cooling and electrical-loss components of facility demand | MW |
| G_b,t | Output of on-site backup generation | MW |
| G_c,t | Output of a co-located host generator attributable to the site under a netting arrangement | MW |
| D_s,t ≥ 0 | Discharge of storage (UPS, battery, thermal) | MW (electric equivalent) |
| ΔL_t | Grid-visible reduction relative to the baseline L⁰_t | MW |
| d | Duration of an instruction | h |
| E_UPS, E_BESS, E_th | Usable energy in UPS, battery and thermal storage | MWh (electric equivalent) |
| σ(d) | Substitution share of combustion in operator-controllable reduction over duration d | – |
| EF_p,k | Emission factor of pollutant p for engine class k at load fraction ℓ | g/kWh |
| MD_p,c,s,h | Marginal damage of pollutant p emitted in location c, season s, hour h, stack class | USD/t |
| VOLL | Value of lost load | USD/MWh |
| R | Network transmission rate | USD/MW-yr |
| W | Set of 12CP windows in a billing year | – |

### 3.2 Response attribution

For any instruction and baseline, ΔL_t = ΔP_IT,t + ΔP_cool,t + ΔP_loss,t + D_s,t + G_b,t + G_c,t (EF §2). The terms are grouped by controlling party. Tenant: ΔP_IT. Operator: ΔP_cool, ΔP_loss, D_s, G_b. Host generator: G_c, under the netting arrangement. The substitution share over an instruction of duration d is

σ(d) = ∫ G_b,t dt / ∫ (ΔL_t − ΔP_IT,t) dt,

the fraction of operator-supplied reduction that is behind-the-meter generation. The tenant term is reported separately and is zero in the operator-only scenario.

### 3.3 Instrument–resource map

Each instrument i is a tuple (trigger, notice τ_i, duration d_i, metered quantity, counterparty, compensation, eligible resources, emission constraints). Examples: SB6 deploy-or-curtail (EEA-linked trigger, notice per ERCOT threshold, backup or curtailment, uncompensated); co-location curtailment under §39.169 and §25.205; DOE 202(c) (backup operation beyond permit limits); 12CP charge (price on demand in W); LLMBD (floor on billing demand); LLDMS as proposed (procured, ≥ 24 h notice); wholesale price. The map is encoded as machine-readable instrument specifications (`specs/instruments/*.yaml`) validated by schema, and each field cites the register (EF §3).

### 3.4 Damage-adjusted reliability value

For a deployment schedule G_b over an event e,

V_e = VOLL · ΔEUE_e + Σ_t λ_t · ΔL_t · 1[market-settled] − Σ_t Σ_p Σ_k MD_p,c,s,h · EF_p,k · G_b,k,t − C_fuel − C_wear,

where ΔEUE_e is the reduction in expected unserved energy attributable to the deployment, computed from the reconstructed shortfall (Component L). The middle term appears only in scenarios where the reduction is market-settled; SB6 deployments are not. The first term is reported with alternative VOLL values and is never combined with damages into a single number without the components shown (EF §4).

### 3.5 Netting algebra for co-located load

With D_W(L) the mean demand over 12CP windows, a co-located load L metered gross has determinant D_W(L). Metered net of host output, it has D_W(max(0, L − G_c)). The transmission cost shifted to other customers under revenue neutrality is R · D_W(min(L, G_c)) to first order, and the rate rises by the factor ΣD / (ΣD − D_W(min(L, G_c))) (EF §5).

### 3.6 Propositions used by the extension

| ID | Statement | Use |
|---|---|---|
| P10 | **Ride-through bound.** If the operator reduces grid demand by ΔP for duration d without tenant curtailment, then σ(d) ≥ 1 − (E_UPS + E_BESS + E_th + ∫ΔP_cool dt)/(ΔP·d). Hence σ(d) → 1 as d grows, at a rate set by stored energy | H11 |
| P11 | **LLMBD and self-generation.** For a covered new interconnection under gross metering, self-generation has no transmission value. Under net metering, self-generation in coincident-peak windows acts only through the NCP term, because the 12CP term never binds (P2); its value is positive only if it lowers the load in every interval attaining the annual NCP and NCP > 0.85·CPD | H16 |
| P12 | **Dilution of CP self-generation value.** For a non-covered site, the expected transmission value per hour of CP-window self-generation equals the incentive density π of the parent program. Moving from 4 to 12 windows changes it by the parent program's dilution and attainability factors. Emissions per dollar of transmission avoided rise as π falls | H16 |
| P13 | **Netting cost shift.** Under net metering, the shifted determinant equals D_W(min(L, G_c)). It is bounded by min(L, mean G_c over W) and attains the bound when G_c ≥ L in every window | H14 |
| P14 | **Damage-weighted deployment.** With linear damages, independent sites and a required aggregate reduction, ordering sites by damage per MWh minimizes total damages (fractional knapsack). With near-field constraints (nonlinear in co-located engine count), the ordering is a heuristic whose optimality gap is computed by MILP | H15 |

---

## 4. Hypotheses, estimands and falsifiability

Hypotheses continue the parent program's numbering. Each has an estimand, a decision rule fixed before results, and the result that would refute it. Thresholds are not changed after results.

### H9 — Public records recall a known population and support a near-complete census (Q9)

- **Estimand.** Recall r_s = |K ∩ S_s| / |K| of each source s on the known population K (CyrusOne's company-published Texas facilities at the vintage cutoff, each with an address). Union recall r_∪. A multiple-systems estimate N̂ of operating Texas data centers above a stated size threshold, with a 95 % interval.
- **Hypothesis.** r_∪ ≥ 0.95. At least two sources have r_s ≥ 0.8. The estimated unseen fraction (N̂ − n_obs)/N̂ ≤ 0.10, with an upper 95 % bound ≤ 0.20.
- **Decision.** Supported if all three hold. Recall is reported with exact binomial intervals given |K|. Because K is larger and more visible than the average facility, recall on K is treated as an upper bound for small facilities, and the multiple-systems model includes size covariates.
- **Refutation.** r_∪ < 0.90, or an unseen fraction whose upper bound exceeds 0.30, means public records cannot support a census. The dataset is then released as a documented partial inventory.

### H10 — The existing permitted fleet meets the SB6 backup threshold far more often than the planned fleet (Q10)

- **Estimand.** β_j = permitted backup generating capacity (MW electrical) / site demand capacity (MW) for each existing site j where both are public. The fraction of existing sites with β_j ≥ 0.5 and the median of β_j. The comparison value for the planned fleet is ERCOT's tabulation: 118 of 243 planned large loads, a fraction of 0.49.
- **Hypothesis.** β ≥ 0.5 for ≥ 90 % of existing permitted sites, median β ≥ 1.0, and the existing-fleet fraction exceeds the planned-fleet fraction by ≥ 0.3.
- **Decision.** Supported if the lower 95 % bootstrap bound of the existing-fleet fraction is ≥ 0.85, the median's lower bound is ≥ 1.0, and the lower bound of the difference is ≥ 0.3. Sites with both quantities public are a selected subset, so their size distribution is compared with the full census. Most existing sites are not new or expanded interconnections subject to the §37.0561(c) standards (LL-03), so the result describes the fleet that emergency orders of the DOE 202(c) type can reach, while the SB6 instrument reaches the planned fleet.
- **Why it matters.** If the planned fleet is much less diesel-backed than the existing one, directed curtailment of new loads will more often mean real reductions in computing or the use of on-site gas, and less often engine substitution. H11 is evaluated separately for the two designs.

### H11 — Operator-only curtailment longer than ride-through is combustion (Q11)

- **Estimand.** σ(d, T_out) from the digital twin for each modeled campus, d ∈ {0.25, 0.5, 1, 2, 4, 8} h, T_out across the observed seasonal range, over envelope draws of unobserved parameters. Campuses are classed as diesel-backed (the existing fleet and the 118 planned large loads above) or without material diesel backup (planned designs representing more than 100 GW of requested demand in ERCOT's tabulation).
- **Hypothesis.** σ(d) ≥ 0.9 for d ≥ 0.5 h at every modeled diesel-backed campus in ≥ 90 % of envelope draws. For campuses without diesel, the attribution (IT reduction, gas generation, storage) is reported without a hypothesis. The sustainable cooling reduction over 0.5 h is ≤ 5 % of facility demand when T_out ≥ 35 °C.
- **Decision.** Supported if both hold. Reported with the full distribution over draws.
- **Refutation.** Any campus with σ(1 h) < 0.7 in more than 10 % of draws, which would identify a design (for example large thermal or battery storage) that escapes the trap.

### H12 — Damages are small against avoided shed but large against prices ahead of it (Q12)

- **Estimand.** D̄_e,j = health damages per MWh of backup deployment at site j in event e, from each reduced-complexity model, with valuation choices stated. Ratios D̄/VOLL and D̄/λ_RT, where λ_RT is the contemporaneous real-time hub price.
- **Hypotheses.** (a) In hours where deployment avoids EEA3 load shed in the replay, D̄/VOLL < 0.1 for every model and site. (b) In hours where deployment precedes EEA2 (Watch or EEA1 conditions), D̄ exceeds λ_RT in ≥ 50 % of site-hours. (c) For sites in the three ozone nonattainment areas, summer-afternoon D̄ is ≥ 1.5 times winter D̄ for the same site and engine class, in models that resolve season.
- **Decision.** Each part is decided separately; disagreement among models is reported as such.

### H13 — Simultaneous campus deployment can exceed the 1-hour NO₂ standard beyond the fence line (Q13)

- **Estimand.** Modeled 1-hour NO₂ at receptors on and beyond the property line during simultaneous operation of a campus's full engine fleet, using the meteorology of the hours of historical emergency events. AERMOD with NO₂ treatment per EPA guidance where meteorological preprocessing is feasible; otherwise a conservative Gaussian screening model.
- **Hypothesis.** For campuses of ≥ 100 MW, modeled concentrations exceed 188 µg/m³ (100 ppb) at some off-property receptor in ≥ 50 % of event hours.
- **Decision.** Supported if it holds under AERMOD. Screening results alone support only a "cannot be excluded" statement. Results are reported for an archetype campus layout in the main text. Named-site results appear in the SI as labeled hypothetical scenarios.

### H14 — Net metering of co-located load removes most of its 12CP determinant, least in shoulder months (Q14)

- **Estimand.** f_m = D_W,m(min(L, G_c)) / D_W,m(L) by month m, for a 400 MW co-located load and the Thad Hill units' historical output at the parent program's reconstructed 12CP windows. The annual cost shift R · D_W(min(L, G_c)) and the revenue-neutral rate effect at ERCOT scale for the public co-location pipeline.
- **Hypothesis.** Annual f ≥ 0.8, and f_m in March–May and October–November is lower than in June–September by ≥ 0.1, reflecting planned-outage seasons.
- **Decision.** Supported if both hold across replay years. The netting interpretation that the adopted rules actually require (if determinable from the register) is reported as primary; the others as alternatives.

### H15 — Damage-weighted deployment delivers equal reliability at substantially lower damages (Q15)

- **Estimand.** Total damages at equal aggregate MW for orderings: pro rata; damage-weighted (P14); cleanest technology first; battery first; and tenant-IT first (costed with archetype compute values).
- **Hypothesis.** Damage-weighted ordering reduces damages by ≥ 30 % relative to pro rata in ≥ 80 % of replayed events.
- **Decision.** Supported if it holds with the census and emission-factor uncertainty propagated.

### H16 — The LLMBD and 12CP weaken the incentive to self-generate at coincident peaks (Q16)

- **Estimand.** Private transmission value per MWh of CP-window self-generation for covered and non-covered sites under 4CP, 12CP and 12CP with LLMBD, using the parent program's attainability results. The induced self-generation hours of an optimizing site holding a non-emergency authorization, and the implied NOₓ per GW of such capacity.
- **Hypothesis.** For covered new interconnections, CP-window self-generation has zero value through the 12CP term and value through the NCP term only in the case stated in P11. For non-covered sites, attainable value per self-generation hour falls by ≥ 50 % from 4CP to 12CP.
- **Decision.** The first part is a proposition tested by property tests. The second is decided on out-of-sample attainability with bootstrap intervals.

### Interpretation rules

A hypothesis is reported as supported, not supported, or undetermined (when intervals straddle the threshold). Model disagreement is reported, not averaged away. No threshold is changed after results.

---

## 5. Integrated research components

Eight components produce the evidence for H9–H16. They continue the parent program's lettering. Data products carry DS identifiers in `DATA_CONTRACTS.md`; experiments carry E identifiers in `EXTENSION_EXPERIMENTS.md`.

### Component I — Large-load instrument register and machine-readable instruments

**Purpose.** A clause-traceable register of every provision that governs large-load curtailment, backup generation, co-location and emergency-engine operation in Texas, encoded as instrument specifications the models read.

**Inputs.** SB 6 enrolled text and PURA as amended; adoption orders for §§25.194, 25.205 and 25.370; the §25.521 proposal; the 12CP order (Project No. 58000); ERCOT market notices, workshop materials and revision requests; DOE 202(c) applications and orders; 40 CFR 60 Subpart IIII and 63 Subpart ZZZZ; 40 CFR 1039 and 89 engine standards; TCEQ PBR §106.511, the Standard Permit for Electric Generating Units and its natural-gas EGU counterpart; TCEQ Rule Project 2026-021-113-AI; EPA interpretive letters; ozone designations in 40 CFR 81.344.

**Outputs.** `LARGE_LOAD_REGISTER.md` (entry ID, citation, verbatim extract, status, model consequence, interpretation alternatives). `specs/instruments/*.yaml` validated against an `InstrumentSpec` schema. `PUBLIC_RECORD_REGISTER.md` entries for regulatory facts about named projects.

**Methods.** Primary-text reading. Crosswalk from clause to model field. Ambiguities are encoded as alternative specifications whose consequences are quantified (E19). Examples: whether contracted peak demand and NCP for the LLMBD are measured gross or net of backup; the netting basis for co-located load in 12CP determinants; which ERCOT conditions count as "deploying all available market services".

**Data.** DS-45 (Texas Register and PUCT filings), DS-46 (DOE documents), DS-40 (eCFR), DS-36 (ERCOT notices).

**Validation.** Every instrument field traced to a clause or flagged as an interpretation. Two independent readings of each interpretation-bearing clause (initial and re-read from the primary PDF) must agree, or the clause is encoded with alternatives.

**Failure modes and fallbacks.** If a provision is amended after the cutoff, the instrument spec is versioned and affected experiments are rerun. If ERCOT's curtailment revision requests are not adopted, deployment rules are evaluated as labeled scenarios.

**Acceptance criteria.** 100 % of instrument fields traced; zero schema violations; every interpretation alternative evaluated in E19.

### Component J — Public-record census of Texas data centers (`dcatlas`)

**Purpose.** An open, reproducible, validated census of Texas data centers with location, size, operator or owner entity, and generator fleet, with explicit coverage estimates.

**Inputs.** TDLR Texas Architectural Barriers project registrations (DS-30: project and facility names, owner entity, address, scope, square footage, estimated cost, dates). TCEQ Central Registry regulated entities and air authorizations: PBR registrations, standard permits, NSR permits and federal operating permit documents (DS-31, DS-32). TCEQ Point Source Emissions Inventory site summaries (DS-33). ERCOT large-load and data center reports at their published aggregation (DS-37). PUCT large-load and net-metering filings (DS-45). County and municipal tax-abatement agreements where published in machine-readable form (DS-47, conditional). Company facility disclosures (DS-44).

**Outputs.** `Facility` records (canonical ID; names and aliases; entity; geocoded point and county; status; size fields with provenance; generator fleet with counts, ratings, fuel and tier where public; source links). `SourceRecord` records with linkage to facilities. Coverage table. Multiple-systems estimates. A versioned dataset (Parquet, CSV, GeoJSON) with a data dictionary.

**Methods.**

1. *Acquisition.* Scripted queries with retrieval metadata and checksums. Respectful rate limits. Only fields needed for the census are retained.
2. *Classification.* Rule-based and keyword classification of data center records (scope text, facility names, SIC/NAICS codes such as 518210 where present). A hand-labeled validation sample reports precision and recall of the classifier.
3. *Entity resolution.* Probabilistic record linkage (Fellegi–Sunter, implemented with splink) on normalized names, entity names, addresses and coordinates. Blocking by county and street. Thresholds are chosen on a hand-labeled pair sample, and pairwise precision and recall are reported.
4. *Geocoding.* U.S. Census Geocoder with match-quality flags. Manual review is limited to records that fail, using only the public record's own address text.
5. *Multiple-systems estimation.* Log-linear capture–recapture models over source-inclusion histories with model selection by information criteria. A Bayesian latent-class model (LCMCR) handles heterogeneity. Size covariates and known-population recall from K (H9) serve as calibration checks.
6. *Personal data.* TABS and permit records can contain names and telephone numbers of individuals (contacts, registered accessibility specialists). The census stores only entity-level fields; personal data are dropped at parse time, and a test fails if any personal-name field reaches `data/interim/`.

**Validation.** Recall on K by source (E21). Pairwise linkage precision ≥ 0.95 and recall ≥ 0.90 on the labeled sample. Geocoding match rate ≥ 0.95 at street level for facilities with addresses. Agreement of county-level facility counts and MW totals with ERCOT's published aggregates where comparable, reported with differences explained.

**Uncertainty.** Linkage uncertainty is propagated by resampling links at their posterior match probabilities. Multiple-systems intervals. Classification error from the labeled sample.

**Interfaces.** `dcatlas.acquire.<source>(config) -> RawBatch`; `dcatlas.parse.<source>(raw) -> DataFrame[SourceRecord]`; `dcatlas.link.resolve(records, model) -> LinkResult`; `dcatlas.estimate.mse(histories, covariates) -> MSEResult`; `dcatlas.export.release(facilities, version) -> Path`.

**Failure modes and fallbacks.** If a source blocks automated access or its terms forbid it, that source is excluded and the census is labeled accordingly; access controls are never circumvented. If generator details are redacted as confidential in permit documents (as some are), fleet fields are left missing with a reason code, never imputed into the dataset. Imputation happens only inside models, as envelopes.

**Acceptance criteria.** Every record traceable to a retrieved source file with checksum; linkage and geocoding thresholds met; coverage and recall reported; zero personal-data fields in released outputs.

### Component K — CyrusOne public-record digital twin and facility flexibility model (`cpflex.facility`)

**Purpose.** Physics-based models of colocation campuses that give the flexibility envelope of each operator-controlled resource by duration and outdoor temperature. They are parameterized from public records for CyrusOne's Texas facilities and from archetypes for the wider fleet.

**Inputs.** Public facility parameters (DS-44, DS-30, DS-32: building area, announced MW, engine counts, ratings and tiers, fuel storage where stated, cooling type); NOAA hourly weather at the nearest station (DS-11); engineering parameter envelopes from published standards and literature (UPS autonomy, chiller performance curves, thermal mass, inlet-temperature envelopes).

**Outputs.** `Campus` objects; flexibility envelopes F_r(d, T_out) for each resource r; σ(d, T_out) distributions; engine-dispatch schedules for Components L–N.

**Methods.** Facility model: P_fac = P_IT + P_cool(T_out, setpoints, P_IT) + P_loss(P_IT). Cooling uses performance curves for air-cooled chillers and direct-expansion units as functions of dry-bulb temperature and part-load ratio. A lumped thermal-capacitance model of the data hall and chilled-water loop limits setpoint relaxation by IT inlet limits. UPS and battery models include usable energy, power limits, efficiency and the reserve held for ride-through. Engine models cover start time, minimum stable load, part-load fuel and emission curves, fuel inventory and redundancy configuration. The operator's curtailment problem for an instruction (ΔP, d) is a small LP or MILP minimizing operator cost subject to IT-service constraints. Its solution gives the resource mix and σ (EF §2, §6).

**Assumptions requiring explicit configuration.** Redundancy configuration (N+1, 2N, distributed redundant). Share of the UPS reserve held back from grid service. Permissible inlet-temperature excursion. Engine load-sharing policy. Each is a named parameter with an envelope and a source.

**Validation.** Energy conservation per interval (residual ≤ 10⁻⁶ MWh). Limiting cases: zero storage gives σ = 1 for any positive operator-only reduction; infinite storage gives σ = 0; P10 bound verified against LP solutions on 10⁴ random instances. Cooling model reproduces published performance curves within their stated tolerance. Modeled annual PUE for air-cooled designs falls within published ranges for comparable facilities.

**Uncertainty.** Envelopes over unobserved parameters, sampled by Sobol sequences. No probability claims for private design choices.

**Interfaces.** `cpflex.facility.Campus.from_records(records, envelope) -> Campus`; `cpflex.facility.flex_envelope(campus, d, weather) -> Envelope`; `cpflex.facility.respond(campus, instruction, weather) -> Response`.

**Failure modes and fallbacks.** Where public records do not determine engine fleets for a CyrusOne facility, the twin uses archetype envelopes and the facility is labeled "archetype-parameterized" in every output.

**Acceptance criteria.** All limiting cases and P10 tests pass. Every named-facility parameter carries a register citation or an envelope label. Outputs carry the provenance class `simulated_outcome`.

### Component L — Emergency-event catalog, shortfall reconstruction and deployment replay (`cpflex.emergency`)

**Purpose.** A catalog of ERCOT emergency and near-emergency events, 2011–2026, with reconstructed shortfalls. It supports a replay of fleet-scale backup deployment under alternative rules and measures the reliability contribution of each.

**Inputs.** ERCOT market notices on EEA, Watch, conservation appeals, and the 202(c) period (DS-36; parent DS-09). ERCOT event reports for February 2011, February 2021, 6 September 2023 and January 2026 (DS-36). Real-time reserve and price-adder data (parent DS-07, DS-08). Physical responsive capability or reserve series where public (to verify by product). System demand and generation (parent DS-04, DS-05). Census facilities with backup capacity (Component J).

**Outputs.** `EmergencyEvent` records (start, end, maximum EEA level, firm load shed MW and duration where applicable, reserve trajectory, weather regime). Counterfactual reserve trajectories with deployment. ΔEUE, avoided shed MW·h, and escalation-avoidance indicators by rule.

**Methods.** Shortfall reconstruction from reserves and load-shed records. Deployment rules from instrument specs: BSCL as noticed; DOE 202(c) style; pre-EEA threshold; damage-weighted; battery first. Availability of fleet backup is drawn from census capacity, engine start reliability and fuel limits. Counterfactual escalation uses ERCOT's EEA thresholds on reserve. ΔEUE is computed against the actual shed where it occurred, and against a probabilistic shortfall distribution for near-events, using forecast-error distributions from the parent Component C.

**Validation.** Event timings and maximum EEA levels match ERCOT notices for 100 % of catalog events. Load shed MW and durations match ERCOT's published event reports. Reserve trajectories reproduce published values where both exist.

**Uncertainty.** Fleet availability Monte Carlo (2,000 draws per event). Shortfall uncertainty for near-events. Census uncertainty from Component J.

**Interfaces.** `cpflex.emergency.build_catalog(notices, reports, system) -> EventCatalog`; `cpflex.emergency.replay(event, fleet, rule, draws) -> ReplayResult`.

**Failure modes and fallbacks.** If no public reserve series covers an event, it is analyzed with load-shed records only and labeled. Winter Storm Uri is analyzed as a case with its own caveats (fuel-supply failures, the scale of shed), not pooled.

**Acceptance criteria.** Catalog validation complete. Monte Carlo standard error of ΔEUE ≤ 5 % of its mean per event. Every replay labeled `simulated_outcome`.

### Component M — Emissions, regional health damages and near-field concentrations (`cpflex.externality`)

**Purpose.** Pollutant emissions from every deployment schedule. Regional health damages from an ensemble of reduced-complexity models. Near-field 1-hour NO₂ for campus-scale simultaneous operation.

**Inputs.** Engine emission factors by tier and load fraction (EPA certification standards and AP-42; DS-40); engine fleets (Components J, K); deployment schedules (Components L, N); EASIUR marginal social costs by grid cell and season (DS-38); InMAP source–receptor matrix and an AP-family model where accessible (DS-39, conditional); population (DS-43); AERMOD and AERMET with surface and upper-air meteorology (DS-42); ozone and NO₂ monitor data for context (DS-41).

**Outputs.** Emissions by pollutant, site and hour. Damages by model, pollutant pathway, site, season and hour, with valuation metadata. Near-field concentration fields and receptor exceedance statistics. Seasonal damage ratios.

**Methods.** Emissions: E_p = Σ_k EF_p,k(ℓ) · G_b,k · Δt, with part-load adjustment. Regional damages: MD lookup by location, season and release height, converted to a common dollar year and VSL. Each model's native concentration–response choice is reported, and a harmonized-VSL variant is added. Ozone pathways are included where a model provides them and are otherwise reported as a bounded omission. Near field: AERMOD with the Tier 2 ambient ratio method (ARM2) for NO₂, receptor grid at fence line and beyond, building downwash from public footprint geometry, and meteorology for event hours. A conservative Gaussian screening model is used where AERMET inputs cannot be assembled; it is labeled as screening.

**Validation.** EASIUR lookups reproduce the published online tool for test coordinates. The emission-factor implementation reproduces certification limits at rated load. AERMOD setup is verified on EPA test cases distributed with the model. The screening model is shown to be conservative relative to AERMOD on a subset where both run.

**Uncertainty.** Model ensemble spread. Emission-factor ranges by tier and age. VSL alternatives. Meteorological variability across event hours. Engine-fleet envelopes.

**Interfaces.** `cpflex.externality.emissions(schedule, fleet) -> Emissions`; `cpflex.externality.damages(emissions, models, valuation) -> Damages`; `cpflex.externality.nearfield(campus, schedule, met, method) -> Concentrations`.

**Failure modes and fallbacks.** If a model's data cannot be obtained under its terms, the ensemble proceeds without it and the omission is stated. If AERMOD cannot be compiled or fed, only screening results are reported, and H13 is limited to "cannot be excluded".

**Acceptance criteria.** All reproduction tests pass. Every damage value carries model, dollar year, VSL and pathway coverage. Every concentration result is labeled modeled and states its method.

### Component N — Flexibility–externality trade-off, deployment design and tariff interaction

**Purpose.** Combine Components K–M into the damage-adjusted reliability value, compare deployment rules, and quantify how 4CP, 12CP and the LLMBD change incentives to self-generate.

**Inputs.** Replay results (L), damages (M), flexibility envelopes (K), `cpalloc` determinants and incentive densities (parent), archetype compute values (parent Component D).

**Outputs.** V_e by event, rule and valuation. Pareto frontiers of reliability contribution against damages. Dominance frequencies. CP self-generation value and induced hours by regime.

**Methods.** Multi-objective comparison over deployment rules. MILP for damage-minimizing deployment with near-field constraints (P14 gap). Tenant-IT-first scenarios costed with archetype compute values. Self-generation incentive from π under each regime, with the information-attainability factor; P11 property tests.

**Validation.** P14: the greedy ordering equals the MILP optimum when near-field constraints are slack (zero violations over 10⁴ instances). P11: zero violations of property tests over 10⁴ generated load and metering cases.

**Acceptance criteria.** Frontiers computed for every event; dominance reported with uncertainty; all proposition tests pass.

### Component O — Co-located load, netting and the transmission cost base

**Purpose.** Quantify how the treatment of co-located load in 12CP determinants shifts transmission cost, using the host generator's actual output, with Thad Hill as the case and the public co-location pipeline for scale.

**Inputs.** ERCOT 60-day SCED disclosure reports with unit-level output (DS-34). EIA-860 and EIA-923 plant and unit data for Thad Hill (plant 55172) (DS-35). Parent 12CP windows and rates. PUCT net-metering filings and ERCOT co-location reports (DS-45, DS-37). Register interpretations (Component I).

**Outputs.** f_m and annual f for the Thad Hill case. Cost shifts and rate effects for the pipeline under each interpretation. Sensitivity to load profile and generator outage.

**Methods.** Map ERCOT resource names to the plant using the ERCOT resource registration and EIA identifiers. Compute host output at each reconstructed 12CP window and 4CP interval. Apply P13 with `cpalloc` netting rule variants. Compute revenue-neutral rate effects with the parent program's accounting identities.

**Validation.** Unit-to-plant mapping verified by matching EIA-923 monthly net generation to summed 60-day SCED output (difference ≤ 2 % per month, or explained). Accounting residual ≤ $1 per rate period.

**Failure modes and fallbacks.** If unit identities cannot be mapped unambiguously, the case is reported as plant-level with the ambiguity stated. If the adopted rules settle the netting basis, the other interpretations are reported as counterfactual designs.

**Acceptance criteria.** Mapping validated; f_m reported for every replay year; rate effects reconciled.

### Component P — Integration, version 1.0.0, manuscripts and public materials

**Purpose.** Integrate results into manuscripts, applied materials and public comments, and release all software and the census as version 1.0.0.

**Outputs.** §§14–17 deliverables.

**Acceptance criteria.** §20.

---

## 6. Scientific dependency graph and integration

```
Parent program (cpalloc rules, event catalog, stress indicators, π, attainability, archetypes, P2)
        │
        ├──► I  instrument register ──────────────┬──────────────┬─────────────┐
        │                                          │              │             │
        │    J  census (dcatlas) ──► K  digital twin & flexibility ──► L  emergency replay
        │          │                     │                              │
        │          │                     └───────────► M  emissions, damages, near field
        │          │                                                    │
        │          └──────────────────────────────────────────► N  trade-off, design, tariff interaction
        │                                                               │
        └──► O  co-location netting (60-day SCED, EIA, cpalloc) ────────┤
                                                                        ▼
                                                     P  manuscripts, comments, v1.0.0
```

**What integration adds.** A census alone counts facilities. A facility model alone gives engineering envelopes. An air-quality model alone prices tons. Integration links who is instructed (I), what exists (J), what physically responds (K), what reliability the response buys (L), what it costs in health (M), which rule does best (N), and who pays for transmission when generation sits behind the meter (O). That chain is what allows the program to distinguish curtailment that removes demand from curtailment that relocates generation.

---

## 7. Data architecture, legal provenance and data contracts

The parent program's layers, time and money conventions, missingness rules and regeneration targets apply unchanged. Additions:

| ID | Source | Content | Access | Status |
|---|---|---|---|---|
| DS-30 | TDLR Texas Architectural Barriers project search | Project registrations: names, owner entity, address, scope, area, cost, dates | Public web search (www.tdlr.texas.gov) | Verified existence; terms to check |
| DS-31 | TCEQ Central Registry and air authorization search | Regulated entities, authorizations (PBR, standard permits, NSR) | Public web (www2.tceq.texas.gov) | To verify query paths |
| DS-32 | TCEQ federal operating permit documents | Statements of basis, applications, public notices | Public PDFs (www.tceq.texas.gov) | Verified (e.g., 38509, 38610) |
| DS-33 | TCEQ Point Source Emissions Inventory | Site-level annual emissions | Public download | Verified page; content to check |
| DS-34 | ERCOT 60-day SCED disclosure | Unit-level telemetered output and offers | Public MIS / API | Verified product family; access path to set |
| DS-35 | EIA-860, EIA-923 | Plant and generator capacity, monthly generation | Public (www.eia.gov) | Verified host |
| DS-36 | ERCOT notices and event reports | EEA, Watch, conservation, 202(c), BSCL | Public (www.ercot.com) | Verified |
| DS-37 | ERCOT data center report, large-load reports | Aggregates by fuel, zone, status | Public | Verified |
| DS-38 | EASIUR | County marginal social costs, annual and by season, ground level and 150 m and 300 m stacks (2010 USD) | The authors' host (barney.ce.cmu.edu) was unreachable; the county files as distributed by the authors are redistributed in EPA ScienceHub dataset doi:10.23719/1503444 | Acquired; values used at run time and not redistributed |
| DS-39 | InMAP source–receptor matrix marginal values; AP-family model | Marginal damages by grid cell and release layer (2011 USD) | Zenodo record 3590127 (CC BY 4.0); AP-family data sit behind a CAPTCHA-gated download and are not used | InMAP acquired; AP-family omitted |
| DS-40 | eCFR; EPA AP-42; engine certification data | Rule text, emission factors | Public | AP-42 §3.4 acquired; certification data not used |
| DS-41 | EPA AQS / TCEQ TAMIS | Monitor concentrations | Public | To verify |
| DS-42 | NOAA ISD and upper-air soundings | AERMET inputs | Public | Partly verified (ISD in parent) |
| DS-43 | Census ACS and TIGER | Population and geography | Public | To acquire |
| DS-44 | Company disclosures | CyrusOne facility pages, sustainability reports, press releases | Public | Verified pages; to archive |
| DS-45 | Texas Register, PUCT Interchange | Rules, orders, filings | Public | Verified |
| DS-46 | DOE 202(c) documents | Applications, orders, reports | Public (www.energy.gov) | Verified |
| DS-47 | Local tax-abatement agreements | Facility commitments | Varies | Conditional |
| DS-48 | EPA ECHO ICIS-Air | Clean Air Act facilities with NAICS, emissions class and regulatory subparts (including 40 CFR 60 IIII and 63 ZZZZ) | Public bulk download (echo.epa.gov) | Verified; acquired |
| DS-49 | EPA sector-based PM2.5 and ozone benefit-per-ton estimates (2024 release) | State-level values for stationary internal combustion engines, PM2.5 and ozone pathways, analysis year 2025 (2019 USD), with the technical support document | Public (gaftp.epa.gov, www.epa.gov) | Acquired |
| DS-50 | EPA SCRAM regulatory dispersion models | AERMOD, AERMET and BPIP-PRIME source code, user guides, release memoranda and test cases | Public (gaftp.epa.gov/Air/aqmg/SCRAM) | Acquired; compiled and validated (PR-20) |
| DS-51 | PJM 5CP publications and Manual 19 | Published summer coincident peaks and the 5CP definition | Public (www.pjm.com) | Acquired (E36) |
| DS-52 | NREL utility-scale battery cost projections (2025 update) | Installed cost of 4-hour lithium-ion systems | Public (docs.nrel.gov) | Extracted value (E33) |

**New provenance classes.** `permit_record`, `company_disclosure`, `modeled_concentration`, `modeled_damage`. Figures display them. A test fails if a modeled concentration or damage is plotted without a "modeled" label.

**Personal data.** Only entity-level fields are retained (Component J). Individual names, telephone numbers and e-mail addresses are dropped at parse time and never released.

**Licensing.** Federal and Texas public records are used as public information. Company web pages are cited and archived for verification, not redistributed. Model datasets (EASIUR, InMAP, AP-family) are used under their stated terms; derived results are released, and raw files only where the terms permit.

---

## 8. Validation, benchmarking and independent evidence

Levels 1–12 of the parent program apply to reused components. Additions:

| Level | What is validated | Independent evidence | Metric and threshold | Status label |
|---|---|---|---|---|
| 13 | Instrument encoding | Primary texts (Component I) | 100 % traced | verified instrument |
| 14 | Census completeness | Known population K; ERCOT aggregates | H9 criteria | validated census |
| 15 | Record linkage | Hand-labeled pairs | Precision ≥ 0.95, recall ≥ 0.90 | verified linkage |
| 16 | Facility physics | Limiting cases; published performance curves; P10 | Zero violations; curves within tolerance | verified facility model |
| 17 | Event catalog | ERCOT notices and event reports | 100 % match of timing and maximum level | benchmarked catalog |
| 18 | Damage lookups | EASIUR online tool; model documentation | Exact reproduction of test points | verified damages |
| 19 | Dispersion modeling | EPA AERMOD test cases | Reproduction of reference outputs | verified dispersion |
| 20 | Host-generator mapping | EIA-923 monthly generation | ≤ 2 % monthly difference or explained | reconciled mapping |
| 21 | Operating realism | TCEQ emissions inventory: reported annual engine emissions imply run hours | Modeled testing-only hours consistent with reported emissions for sites where both exist | plausibility-checked operations |

Level 21 is the strongest available check on how engines are actually used, short of operator data. It constrains baseline run hours and is reported as a plausibility check.

---

## 9. Statistical methodology and uncertainty quantification

| Method | Purpose | Notes |
|---|---|---|
| Fellegi–Sunter record linkage (splink) | Entity resolution | Parameters by expectation maximization; thresholds on labeled pairs |
| Log-linear capture–recapture | Census coverage | Model selection by AIC/BIC; interaction terms for dependent sources |
| Bayesian latent-class capture–recapture | Heterogeneous catchability | Posterior intervals; sensitivity to the number of latent classes |
| Exact binomial intervals | Recall on known population | Clopper–Pearson |
| Sobol sampling and Morris screening | Facility envelopes | Independent engineering parameters only |
| Monte Carlo with common random numbers | Fleet availability, shortfalls, emission factors | Seed hierarchy (event, rule, draw) |
| Model ensembles | Health damages | Spread reported; no model weighting |
| Bootstrap by event | Rule comparisons | Events as resampling units |
| MILP optimality gaps | Deployment design | Reported per event |

| Uncertainty source | Treatment |
|---|---|
| Census completeness and linkage | Multiple-systems intervals; link resampling |
| Unobserved facility design | Envelopes; no probability claims |
| Engine emissions | Tier and load-fraction ranges |
| Atmospheric response | Model ensemble; seasonal resolution; ozone coverage stated |
| Valuation | VSL and dollar-year alternatives shown separately |
| Meteorology | Event-hour meteorology; multiple years for archetype runs |
| Shortfall counterfactual | Forecast-error distributions; case treatment for Uri |
| Regulatory interpretation | Alternative instrument specs (E19) |

Rare events are not given precision from interval counts. Emergency events are the unit of analysis, and their number is stated with every result.

---

## 10. Computational experiments

| ID | Question | Primary outputs | Hypothesis |
|---|---|---|---|
| E19 | Encode instruments; evaluate interpretation alternatives | Register crosswalk; consequence table | — (validation) |
| E20 | Acquire, classify and link census records | Linkage metrics; facility table | — (validation) |
| E21 | Known-population recall and coverage estimate | Recall by source; N̂ with interval | H9 |
| E22 | Backup capacity ratios | β distribution | H10 |
| E23 | Reported emissions and implied run hours | Plausibility table | — (Level 21) |
| E24 | Flexibility envelopes and σ for twin and archetype campuses | σ(d, T) distributions | H11 |
| E25 | Emergency-event catalog and shortfall reconstruction | Event table | — (validation) |
| E26 | Fleet deployment replay under alternative rules | ΔEUE, escalation avoided | H12, H15 inputs |
| E27 | Emissions and regional damages by event, site, season and model | Damage tables; seasonal ratios | H12 |
| E28 | Near-field NO₂ for simultaneous campus deployment | Concentration fields; exceedance statistics | H13 |
| E29 | Host-generator output at 12CP and 4CP windows | f_m by year | H14 |
| E30 | Co-location cost shift and rate effect at ERCOT scale | Shift and rate tables | H14 |
| E31 | Deployment-rule comparison and Pareto frontiers | Frontiers; dominance | H15 |
| E32 | CP self-generation value under 4CP, 12CP and LLMBD | Value and hours by regime | H16 |
| E33 | Substitutes: batteries, thermal storage, tenant IT incentives | Cost and σ curves | H11, H15 robustness |
| E34 | Robustness and ablations | Ablation table | all |
| E35 | Analytical limits and negative controls for P10–P14 | Test report | P10–P14 |
| E36 | Portability: a non-ERCOT coincident-peak rule in `cpalloc` | Reproduction of published determinants | release criterion |

---

## 11. Scientific software architecture

### 11.1 Package boundaries

`dcatlas` knows nothing about tariffs or grids; it produces facilities. `cpflex.facility` consumes facility parameters, not census internals. `cpflex.emergency` consumes instrument specs and fleets. `cpflex.externality` consumes schedules and fleets. `cpalloc` remains independent of computing loads.

### 11.2 Repository additions

```
packages/dcatlas/src/dcatlas/{acquire,parse,link,geocode,estimate,export,schemas}.py
packages/cpflex/src/cpflex/facility/{campus,cooling,storage,engines,respond}.py
packages/cpflex/src/cpflex/emergency/{catalog,shortfall,rules,replay}.py
packages/cpflex/src/cpflex/externality/{emissions,damages,nearfield,valuation}.py
packages/cpalloc/src/cpalloc/rulespecs/{ercot_12cp_netting_*.yaml, <non-ERCOT rule>.yaml}
specs/instruments/*.yaml
specs/schemas/{facility,instrument,event}.yaml
studies/txdc/{config,workflow,figures,tables}/
docs/site/  (documentation site sources)
paper/{flagship,census,colocation,comments,technical_note_x,policy_brief_x}/
```

### 11.3 Core data objects

`Facility`, `SourceRecord`, `LinkResult`, `MSEResult` (dcatlas); `Campus`, `Envelope`, `Response`, `EmergencyEvent`, `ReplayResult`, `Emissions`, `Damages`, `Concentrations` (cpflex); `InstrumentSpec` (schema). All are pydantic models with units in field metadata and are serialized to Parquet with JSON sidecars.

### 11.4 Command-line interface

`dcatlas acquire|parse|link|estimate|release` and `cpflex facility|emergency|externality` subcommands, each reading a configuration file and writing results with sidecars. Study targets are added to the parent workflow.

### 11.5 Errors, logging and precision

The parent program's conventions apply. Additional rule: every modeled concentration or damage is accompanied by its method and model version in the sidecar.

---

## 12. Software engineering standards and the 1.0.0 contract

- **API freeze.** All public names listed in each package's `__all__` and documented in the API reference are stable from 1.0.0. Removal or incompatible change requires 2.0.0. Deprecations warn for at least one minor release.
- **Typing and style.** mypy strict, ruff with line length 100, as in the parent.
- **Tests.** Unit, property (Hypothesis, ≥ 10⁴ cases for each proposition) and regression tests on result hashes. Coverage ≥ 90 % for `cpalloc` and `dcatlas`, ≥ 85 % for `cpflex`.
- **Continuous integration.** Linux, macOS and Windows × Python 3.11–3.13. Clean-environment install from built wheels. Documentation build with warnings as errors.
- **Documentation site.** MkDocs with API reference generated from docstrings, tutorials built from executed examples, methods and validation pages, and a changelog.
- **Reproducibility.** `make data`, `make experiments`, `make paper` regenerate every artifact; result hashes are recorded.

---

## 13. Documentation, reproducibility and language checks

Every package documents units, assumptions and limitations. Every experiment has a configuration file and a results sidecar. A language check runs over all manuscripts, notes, comments and the README. It flags statements about named companies that assert or imply non-compliance, wrongdoing or intent, and any sentence that presents a model scenario as an observation. Flagged sentences are revised before release.

---

## 14. Scientific figures and tables

Generated from result files only, with the parent program's palette and format conventions.

| ID | Question | Content | Uncertainty | Experiments |
|---|---|---|---|---|
| Fig. X1 | Who controls which megawatts, under which instrument? | Instrument–resource map with controlling parties, notice and duration | none | E19 |
| Fig. X2 | Where are Texas data centers and their engines? | Census map with source coverage, ozone nonattainment areas and the CyrusOne public portfolio highlighted | linkage-probability shading | E20–E22 |
| Fig. X3 | How complete are public records? | Recall by source on K; multiple-systems estimate | exact and posterior intervals | E21 |
| Fig. X4 | What responds when the operator curtails? | σ(d, T_out) and resource stacks for twin and archetype campuses | envelope bands | E24, E33 |
| Fig. X5 | What does deployment buy in each emergency? | ΔEUE and escalation avoided against damages, by event and rule | Monte Carlo bands | E26, E27 |
| Fig. X6 | How do damages per MWh vary by place and season? | County × season damages by model against VOLL and prices | model spread | E27 |
| Fig. X7 | What happens at the fence line? | 1-hour NO₂ fields for an archetype campus during event meteorology | exceedance frequency | E28 |
| Fig. X8 | Who pays when generation sits behind the meter? | Host output at 12CP windows; f_m; cost shift and rate effect | across years | E29, E30 |
| Fig. X9 | Which deployment rule is best? | Pareto frontiers and dominance frequencies | bootstrap | E31 |
| Fig. X10 | Does the reform change the incentive to self-generate? | CP self-generation value under 4CP, 12CP and LLMBD | intervals | E32 |
| Table X1 | Verified instrument register (condensed) | Clause, status, model field | — | E19 |
| Table X2 | Data sources and validation | Source, coverage, provenance, benchmark | — | E20–E23 |
| Table X3 | Hypothesis outcomes H9–H16 | Estimate, interval, decision | as prespecified | all |

---

## 15. Scientific manuscripts and publication strategy

### 15.1 Manuscript 3 (flagship)

- **Working title.** *Giving back the megawatts: who supplies a data center's flexibility when the Texas grid calls, and at what air-quality cost.*
- **Contribution.** §1.4 items 1, 3, 4; H11–H13, H15.
- **Venue category.** Interdisciplinary energy and environment journals (for example *Nature Energy*, *Joule*, *Environmental Science & Technology*, *Environmental Research Letters*). The choice follows the results and each venue's current requirements, which are verified before formatting.
- **Structure.** Abstract; introduction; institutional setting; framework (attribution, σ, P10, damage-adjusted value); data (census, permits, events); methods (twin, replay, damages, near field); validation; results (Figs. X1, X4–X7, X9); discussion (Han et al.; colocation demand-response literature; legal commentary; limitations); methods and SI.

### 15.2 Manuscript 4 (data descriptor)

- **Working title.** *An open census of Texas data centers from public records, validated against a known population.*
- **Contribution.** §1.4 item 2; H9, H10.
- **Venue category.** Data journals (for example *Scientific Data*), whose dataset deposit and description requirements are verified before preparation.

### 15.3 Manuscript 5 (co-location and allocation)

- **Working title.** *Behind whose meter? Co-located large loads, net metering and the transmission cost base under ERCOT's 12CP rule.*
- **Contribution.** §1.4 item 5; H14, H16.
- **Venue category.** Energy policy and regulation journals (for example *Utilities Policy*, *The Electricity Journal*, *Energy Policy*).

### 15.4 Manuscript 6 (software paper), conditional

A software paper on `cpalloc`, `cpflex` and `dcatlas` 1.0.0 is prepared for a venue such as the *Journal of Open Source Software* only once the venue's current eligibility rules are met. JOSS's published policy requires at least six months of public development history. Each requirement is verified at preparation.

### 15.5 Claim–evidence matrix

| Claim type | Example claim (to be confirmed or rejected) | Required evidence | Cannot be supported by |
|---|---|---|---|
| Proposition | Operator-only curtailment beyond ride-through is combustion (P10) | Proof; property tests | — |
| Descriptive | Public records recall r of a known population | E21 with exact intervals | anecdotes |
| Descriptive | Permitted backup exceeds half of site load at most sites | E22 with bootstrap | single permits |
| Counterfactual | Deployment under rule X avoids ΔEUE in event e | E26 with Monte Carlo | gross MW of engines |
| Health | Damages per MWh are D̄ by place and season | E27 across models | one model alone |
| Near field | Simultaneous deployment can exceed 1-hour NO₂ beyond the fence line | E28 with AERMOD | screening alone (only "cannot be excluded") |
| Allocation | Net metering shifts R·D_W(min(L, G_c)) | E29–E30 | nameplate capacity alone |
| Design | Damage-weighted deployment dominates pro rata | E31 dominance ≥ 80 % | normative weights alone |
| Not claimed | Actual operation, contracts or compliance of any company; observed behavioral response to any instrument; measured concentrations | — | any model result |

### 15.6 Completion requirements

As in the parent program: LaTeX sources; BibTeX entries whose DOIs or stable URLs resolve; every number generated through `\V{}` macros from result files and audited in `value_sources.csv`; compiled PDFs; citation check; numerical-claim audit.

---

## 16. Public comments, applied materials and outreach

All materials reuse numbers from result files or from verified register entries. Comments and testimony are written in the first person for the researcher to review, edit and decide whether to submit. Each states that he speaks for himself and is never filed or signed on his behalf.

| ID | Output | Venue and verified status | Content |
|---|---|---|---|
| C1 | Public comment | TCEQ Rule Project No. 2026-021-113-AI (30 TAC §113.1090, Subpart ZZZZ incorporation). Open; comments close 11:59 p.m., 7 January 2027; eComments, mail or the hybrid hearing on 6 January 2027 | Verified facts on the scale of data center emergency engines in Texas and the instruments that now call on them, with an illustrative, sourced calculation. Requests that the commission's response to comments explain how emergency-engine operating limits interact with ERCOT deploy-or-curtail directions under PURA §37.0561(e), DOE 202(c) orders and co-location curtailment, and that TCEQ publish data center engine authorizations in machine-readable form. Bounded to what the rulemaking can address |
| C2 | Comment on ERCOT SB6 curtailment revision requests | Once posted. ERCOT's rules on who may comment, and how, are verified at posting | Attribution of curtailment to resources; damage-aware deployment; reporting of backup deployments |
| C3 | Comment in any open PUCT SB6 implementation project | Verified at preparation | Census, H10 and H14 results as they become available |
| C4 | Comment in any open federal docket on emergency engines or backup generation | Verified at preparation | H12, H13 results |
| A1 | Technical note | `paper/technical_note_x` | Framework, validation, central results with uncertainty |
| A2 | Policy brief (1–2 pages) | `paper/policy_brief_x` | What SB6, 202(c) and 12CP ask of data centers, what responds, and the trade-offs, without advocacy |
| A3 | Interactive census atlas | Published web page built from the released dataset | Map, filters, coverage notes, provenance |
| A4 | Research outreach summary (1 page) | `paper/outreach_x` | Contribution and reproducibility; no affiliation implied; no correspondence sent |
| A5 | Op-ed draft | Venue rules verified at preparation | Only after results; first person; for the researcher's decision |

Declarations (authorship, funding, competing interests, venue-mandated statements) are prepared from each venue's current rules and the researcher's actual circumstances, as items for his confirmation.

---

## 17. Version 1.0.0 release

| Item | Specification |
|---|---|
| Packages | `cpalloc` 1.0.0, `cpflex` 1.0.0, `dcatlas` 1.0.0: sdists and wheels; frozen APIs; migration notes from 0.1.0 |
| Repository | Tag v1.0.0; `CHANGELOG.md` (Keep a Changelog); `CITATION.cff` (CFF 1.2.0) with verified author information and the concept DOI; `.zenodo.json` with related identifiers (parent DOIs, dataset DOI once registered) |
| Dataset | Texas data center census 1.0.0: Parquet, CSV, GeoJSON, data dictionary, provenance, coverage report, license (CC BY 4.0 for derived data) |
| Reproduction bundle | Workflow, configurations, permitted derived data, result manifests and hashes |
| Documentation | Built site; methods and validation pages; tutorials executed in CI |
| Checksums | SHA256SUMS for all artifacts and PDFs; environment manifest |
| Checks | Name checks re-run; clean install on three operating systems; full test suite; documentation build with zero warnings |

Repository deposit, DOI registration, dataset deposit and enabling a documentation site on the researcher's repository are actions for his accounts (§22). No artifact claims a DOI before it is registered.

---

## 18. Resource architecture

| Item | Size or cost | Basis |
|---|---|---|
| Census raw records | ≈ 10⁵–10⁶ registrations scanned; ≈ 10³ data center candidates | TABS and TCEQ volumes; filtered at parse |
| Linkage | ≈ 10⁶ candidate pairs after blocking; minutes on two cores | splink with DuckDB backend |
| Facility envelopes | ≈ 20 campuses × 6 durations × 50 temperatures × 1,024 Sobol draws ≈ 6 × 10⁶ small LPs; vectorized closed forms where P10 is tight, LP on a verification subset | — |
| Replay | ≈ 30 events × 5 rules × 2,000 draws | NumPy vectorized |
| Damages | Lookups; negligible | EASIUR grid |
| AERMOD | ≈ 10 campuses × event hours × ≈ 2,000 receptors; minutes to hours per campus | compiled Fortran |
| 60-day SCED | ≈ 10 years of unit-level disclosures for one plant and system context; ≈ 1–5 GB raw | filtered to relevant units on parse |
| Storage | < 20 GB including raw files | — |
| Memory peak | < 8 GB | — |

---

## 19. Failure modes and scientific contingencies

| Failure | Detection | Response |
|---|---|---|
| A record source forbids or blocks automated access | Terms review; HTTP responses | Exclude the source; label coverage; never circumvent |
| Permit documents redact generator details | Parse flags | Leave missing with reason code; envelopes in models |
| Known population too small for precise recall | |K| | Report exact intervals; add a second fully disclosed operator if one exists |
| Census misses small facilities | MSE heterogeneity | Restrict claims by size class |
| Reserve series unavailable for some events | Catalog | Use load-shed records; label |
| Model dataset terms prohibit use | Terms review | Drop from ensemble; state omission |
| AERMOD inputs cannot be assembled | Preprocessing | Screening only; H13 limited to "cannot be excluded" |
| Unit-to-plant mapping ambiguous | EIA reconciliation | Plant-level analysis; state ambiguity |
| Instruments amended after cutoff | Register monitoring | Version specs; rerun affected experiments |
| Hypotheses contradicted | Decision rules | Report as prespecified |
| A finding could be read as an allegation about a named company | Language check (§13) | Revise wording; keep the scientific content |

---

## 20. Objective acceptance criteria

### 20.1 Component level

The acceptance criteria in §5 apply. A component is complete only when its code has run on the full configuration, its validation outputs exist in `results/validation/`, and its criteria are met or the failure is documented with the claims it restricts.

### 20.2 Extension level

| Area | Criterion |
|---|---|
| Register | Every instrument field traced to a primary clause or evaluated as an interpretation |
| Census | Linkage, geocoding and recall thresholds met or failures reported; no personal data released |
| Facility models | Zero conservation violations; P10 verified |
| Events | Catalog matches ERCOT records |
| Damages | Reproduction tests pass; model, VSL, dollar year and pathway coverage reported for every value |
| Near field | Method stated for every concentration; AERMOD verification on test cases |
| Co-location | Mapping reconciled; accounting residual ≤ $1 |
| Hypotheses | H9–H16 each reported with its prespecified decision |
| Software | Three packages at 1.0.0; CI green on three operating systems; coverage targets met; documentation builds with zero warnings |
| Portability | One non-ERCOT coincident-peak rule encoded with verified clauses and tested |
| Manuscripts | M3–M5 complete with SI, compiled PDFs, citation and numerical audits |
| Public materials | Every claim traceable to a result or register entry; language check passed |
| Independence | No non-public information used; no affiliation implied |

---

## 21. Further extensions

| ID | Question | Feasibility |
|---|---|---|
| XE1 | Observed deployments: once BSCL or LLCM deployments occur, how did facilities respond and what was emitted? | Requires post-deployment public data |
| XE2 | Other grids: does the attribution result hold under PJM's and MISO's backup-generation emergency procedures? | Executable with verified rules and public records |
| XE3 | Water: how do cooling choices that enable flexibility change water use? | Executable with public water data |
| XE4 | Contract design: what operator–tenant contracts make tenant IT curtailment the first responder? | Mechanism-design extension of the colocation literature |
| XE5 | Clean firm backup: at what cost do battery, fuel-cell or gas alternatives remove the trap? | Techno-economic extension of E33 |
| XE6 | Community exposure: how are modeled near-field and regional damages distributed across populations? | Executable with ACS data; careful claim boundaries |

---

## 22. Execution prerequisites and actions reserved to the researcher

**Network access.** In addition to the hosts used by the parent program (`www.ercot.com`, `interchange.puc.texas.gov`, `ftp.puc.texas.gov`, `www.sos.state.tx.us`, `www.eia.gov`, `www.ncei.noaa.gov`, `www.bls.gov`), the extension's acquisition layer requires outbound HTTPS to the following hosts:

- `www.tdlr.texas.gov`
- `www.tceq.texas.gov`
- `www2.tceq.texas.gov`
- `barney.ce.cmu.edu`
- `www.epa.gov`
- `gaftp.epa.gov`
- `aqs.epa.gov`
- `www.ecfr.gov`
- `geocoding.geo.census.gov`
- `www2.census.gov`
- `api.census.gov`
- `www.energy.gov`
- `statutes.capitol.texas.gov`
- `capitol.texas.gov`
- `www.cyrusone.com`

Environments without them run every target except data acquisition, on previously acquired, checksummed files.

**Authenticated source.** ERCOT 60-day disclosure products may be acquired through the ERCOT Public API using the repository secrets already configured, inside the repository's automation, or from public MIS downloads.

**Actions that require the researcher's identity or authority.**

- Submitting public comments (C1–C4).
- Repository, release and dataset deposits, and DOI registration.
- Enabling the documentation site on his repository.
- Preprint and journal submissions, and venue declarations.

All technical and editorial preparation is part of the program; the actions themselves are not taken on his behalf.

---

## Appendix C. Verified anchors for the extension

| Quantity | Value | Source and status |
|---|---|---|
| CyrusOne–Calpine Thad Hill agreement | 190 MW (30 July 2025); phase 2 of 210 MW (3 November 2025); 400 MW total; campus adjacent to Thad Hill Energy Center, Bosque County; first phase > 190,000 sq ft; $1.2 billion infrastructure investment; expected operational by Q4 2026 | Calpine news releases; Power Technology; primary and secondary |
| DFW10 first-phase capacity | 144 MW | Data Center Dynamics; secondary |
| Thad Hill Energy Center capacity | 807 MW nameplate, 763 MW summer, 801 MW winter; three 154 MW combustion turbines (2000–2001), steam units of 95 MW (2001) and 250 MW (2010) | EIA-860 2025 (DS-35); primary. Trade-press "250 MW" refers to the 2010 steam unit |
| CyrusOne SAT2/SAT3/SAT4 | 9554 Westover Hills Blvd, San Antonio, Bexar County; federal operating permit; sources include emergency backup generators | TCEQ statement of basis 38610; primary |
| ERCOT survey on-site generation | ≈ 185 GW total; ≈ 93 GW backup; ≈ 60 GW primary; diesel 71 GW (all backup); batteries 51 GW (1.8 h average) | ERCOT report (10 December 2026), executive summary; primary (SHA-256 of retrieved PDF 128af3080113a4dbbb86dc1304b2dbed8f829d12e72b2f7fb92f9179a59c2155) |
| Planned large loads meeting the SB6 backup threshold | 118 of 243 (≈ 66 GW requested); diesel alone suffices for 87 | Same report, §B.4; primary |
| Texas data centers with minor-source permits since 2024 | ≥ 38 sites; > 2,100 diesel generators | Floodlight / Texas Tribune; secondary |
| DOE national unused backup estimate | > 35 GW | DOE, 24 January 2026; primary |
| 2026 network transmission rate | 75.53 USD/kW-yr | Parent program (PUCT Docket 59080); primary |

## Appendix D. Glossary additions

AERMOD: EPA's regulatory dispersion model. ARM2: ambient ratio method 2 for NO₂/NOₓ conversion. BSCL: backup-supported curtailable load. CPD: contracted peak demand. EASIUR: Estimating Air pollution Social Impact Using Regression. EEA: energy emergency alert. EUE: expected unserved energy. FOP: federal operating permit (Title V). LCMCR: latent-class multiple-recapture model. LLCM: Large Load Curtailment Manager. LLDMS: large load demand management service. MSE: multiple-systems estimation. NAAQS: national ambient air quality standards. PBR: permit by rule. PUN: private use network. RICE NESHAP: national emission standards for stationary reciprocating internal combustion engines (40 CFR 63 Subpart ZZZZ). σ: substitution share. SCED: security-constrained economic dispatch. TABS: Texas Architectural Barriers online system. VOLL: value of lost load. VSL: value of a statistical life.
