# Methods spec

Every measure in the Atlas follows these rules. A new measure inherits them; a measure that needs an exception gets it written here first, then in the registry.

Written November 25, 2026 from the rules the v1 pipeline (`nebraska-economy`) runs today and the v1 About page. Where a rule lives in code, the file is named.

## 1. Counting and dividing

1. Tier, crop-district and statewide figures sum counts first and divide last. They never average county or system rates.
2. "All counties" is the sum of the 93 counties. Jobs BLS assigns to no county are reported beside it, not inside it.
3. Statewide school figures sum every certified system, including systems later merged.
4. Three student counts are in use, because the sources use them. Each measure names its count in the registry `unit` and `note`:
   - **Formula students:** TEEOSA's count for the aid year (Neb. Rev. Stat. 79-1003). Every certification measure.
   - **Average daily membership (ADM):** where students attend, as NDE counts for per pupil cost. Money received and per pupil cost.
   - **Students living in a county (estimate):** each district split by where its 2020 Census children ages 5 to 17 live. County school measures.

## 2. Base periods and real dollars

1. Change measures run from the base period in the registry `base_period` column to the latest period: 2019 for calendar and tax years, 2019-20 for school and aid years. Exceptions are written in the registry (net migration from 2020; farm sales from the 2017 Census of Agriculture).
2. Real dollars use the Midwest CPI-U with 2019 as the base:
   - calendar-year average for economic and property tax data
   - September to August average for school years; an unfinished school year uses the latest 12 published months
   - school adjusted valuation and taxable valuation are deflated by the CPI of their calendar year
3. BEA's state and local government consumption price index is the robustness check. Both deflators are published in `deflators.csv`.
4. Tax years and school years are kept apart. Tax year Y is levied in fall Y and paid inside school fiscal year Y. Neither is subtracted from the other.

## 3. Small bases and reliability

Each rule below is a registry column, so the build applies it without page code.

| Rule | Registry value | Applies to | What the reader sees |
|---|---|---|---|
| Small base | `small_base_field`, `small_base_min` | Payroll job and wage change (under 1,000 payroll jobs); population change and net migration (under 1,000 residents) | Value shown with the `small_n_note` caution |
| Survey margin of error | `acs_cv_over_30_greyed` | ACS income, poverty, education, broadband | Greyed and marked unreliable when the coefficient of variation is over 30%. ACS changes compare 2015-2019 with 2020-2024 and are called significant only at 90% confidence. ACS medians and percents get no tier or all-county value |
| Minimum system size | `min_1000_formula_students` | Matched-cohort growth | Shown only for systems of 1,000 or more formula students. Below that, year-to-year rank correlation is 0.09 at 500+, 0.24 at 1,000+, 0.46 at 3,000+ (`indicators_nep.py`) |
| Agency suppression | `nde_suppression_kept_blank` | NDE outcome and teacher measures | Blank with the missing label |

Values an agency withholds are never estimated and never shown as zero.

## 4. NSCAS results

Source: `_totals()` and `nscas` year selection in `pipeline/indicators_nep.py`; the audit applies the same rule independently in `audit/transforms/40_schools.sql`.

NDE stopped publishing all-grades NSCAS rows with its 2025-26 Education Profile release (November 25, 2026), and kept grade rows. NDE withholds a grade's counts when the group is small or its percent is extreme: every grade it shows has an on-track share between 20% and 82%. So the grades left over are not a fair sample of the system.

1. Proficiency and the subgroup gaps use NDE's own all-grades totals, from the latest year NDE published them (2024-25), labeled with that year. They move to 2025-26 when NDE publishes 2025-26 totals.
2. Where NDE published an all-grades count, it is used as published; a withheld count stays withheld. Only a count NDE did not publish is summed from grades 3 to 8.
3. Summing the grades NDE did show was tested against NDE's 2024-25 totals and rejected: keeping systems with up to 10% of students withheld reaches 44 systems for mathematics, with errors up to 7.3 points.
4. Percents are computed from the counts. NDE's own percent columns are not read.
5. The scale score against the state uses 2024-25, the proficiency year, and growth uses 2025-26 grade rows. Both compare, for grades 3 to 8, the system's grade average with the state's, weighted by the system's tested counts. For the scale score, a withheld grade count is what is left of NDE's all-grades count after the published grades and grade 11. Grade 11 can be no larger than the statewide grade 11 count less every published one. Where every count is published but a score is withheld, NDE's all-grades average gives the grades 3 to 8 average exactly when no grade 11 student is left over. A system is shown when these bounds pin its value within 1 point either way: 119 systems against 14 when any withheld grade blanked it. The identity held within 0.5 points in 29 of 30 checkable systems (one NDE row is off by 7.5). Growth still blanks a withheld grade cell and is shown only for systems of 1,000 or more formula students.

Coverage with NDE's 2024-25 totals: mathematics 221 of 244 systems, English language arts 235, science 121.

## 5. Measure pages

Source: `scripts/atlas/dive.py` and `scripts/atlas/maps.py` (computed and drawn at build), `templates/measure.js` and `templates/dive.js` (tabs, the map and the selected place). One page per measure, `schools/<key>.html` or `counties/<key>.html`, in three tabs. Map holds the map, the highest and lowest five, what's normal and kind of place. Table lists every place, sortable. Relationships holds why by design, what else goes with it and up close. A profile row links to its measure page with that place selected, and the selection and the open tab carry over when the reader switches measures. The section fronts, `schools.html` and `counties.html`, show the first key measure with the index of every measure; the schools front adds the Statewide picture. Old addresses (`dive/<level>/<key>.html`, `?ind=`) redirect and keep `?sel=`, `?vs=` and the step anchor.

1. Every pair of measures is ranked by Spearman rank correlation.
2. Significance: Fisher z with the Spearman variance correction, 1.06 / (n − 3), two-sided normal p.
3. Holm correction at 5% across every measure tested against the one on the page. A result that survives is "stronger than chance"; the rest "could be chance".
4. Within-group check: ranks are demeaned inside each tier (counties) or size band (systems: under 200, 200 to 499, 500 to 999, 1,000 to 4,999, 5,000+). If the within-group correlation falls below half the overall one, the page says the pattern is mostly a gap between groups.
5. Pairs in the same family (`registry/families.csv`, the source of truth) are not tested. They are listed under why by design, because they move together by arithmetic.
6. Mechanism before correlation: why by design states the arithmetic from `registry/mechanisms.csv`. The TEEOSA formula (family s01) and the property tax identity (family c07) get a chart; other families get their one-line reason.
7. Sort order: results that hold come first, strongest first, then the rest. A result that does not hold never sits above one that does.
8. Minimum count: a pair needs at least half the places (122 systems or 47 counties). Pairs below it are listed as too few to test.
9. Every result that holds gets a why line. A mechanism is stated only where arithmetic links the pair: the TEEOSA formula (aid against school adjusted or taxable valuation per student, only when the sign is negative as the formula predicts), the levy (the request divided by taxable valuation, so a levy page states each partner's own rank correlation with taxable valuation per student and counts a link only at 0.3 or more in size), and the three property tax factors for county tax measures. Every other result reads "No formula link" with its own correlation and is called an association. "A board's levy does not change its aid" appears only on TEEOSA aid per student. Levies are tagged "Board sets" and unused authority "Board choice". A test of these rules runs on every page: each holding result is named, each with/against agrees with the sign beside it, and each mechanism line has its arithmetic link. A measure reported by fewer than half the places says so in place of a test count.
10. Up close opens on the strongest result that holds; up to four scatters are drawn. The five places furthest from the line are labeled, labels never overlap, and the selected place is always labeled.
11. Axes: a measure with a long upper tail is cut at its 99th percentile, with the places above drawn as arrows at the edge. A measure whose values all sit far above zero starts at a round number below its minimum, with a break mark.
12. Strength words: under 0.1 negligible, 0.1 to 0.3 weak, 0.3 to 0.5 moderate, 0.5 or more strong.
13. The selected place's formula lines (need, resources, equalization, total aid) are generated from certification fields and tested against the certified total for every system; the property tax identity is tested against the published measure for every county.

## 6. Estimates

Labeled estimates, with their tested error, published on the About page and recomputed every build:

| Estimate | Method | Tested error |
|---|---|---|
| County splits of school students, aid and money | District split by 2020 Census children ages 5 to 17 | 5.6% of taxable valuation placed in the wrong county across the 200 districts that cross county lines (worst district 36%) |
| County real property credits, tax years 2019 to 2021 | Statewide rates applied to county value | 0.4% median, 5.9% worst, tested on certified years 2022 to 2025 |
| LB 1107 credits | Revenue's all-filer totals, split by Revenue's own school and community college split, then by tax base | Untestable assumption: owners claim at the same rate everywhere |

## 7. Preliminary figures and revisions

1. Agencies' own preliminary flags are used where they exist (LAUS, current crop insurance year).
2. Otherwise the rule is fixed in advance: the four latest QCEW quarters, the latest BEA county income year and the latest year of the newest Census population vintage are preliminary.
3. A build that changes no published value stores nothing. Otherwise every changed value is logged in `revisions.csv` with both build dates.

## 8. Maps and color

1. Color breaks are fixed in the registry, so a place changes color only when its data changes.
2. Every map uses exactly one ramp, shows its legend on screen, and labels the selected place with the charcoal-and-card outline.
3. Every change number carries a + or − sign in text, tiles and tables.
4. Bin count equals the registry `breaks` count plus one, and must match the ramp's step count. The test gate checks this.
5. A percent change of +200% or more (three times the base) is shown as the multiple, "12.4 times", in tiles, tables and text. From a small base a percent that large misleads: a system that got $84 per student in 2019-20 and $3,306 now is "39.3 times", not "+3,835.7%". Downloads keep the raw percent, and map colors are unchanged, since those values already fall in the top bin. Declines are bounded at −100% and always show as percents. Source: `fmt.pct_change()`.
6. Each map has a table view with the same values: every place, ranked and sortable, blanks last. Its values must equal the map's, place for place (`test_map_table_has_every_place_and_matches_the_map`).
7. A map download (PNG or SVG) draws the title, legend with counts, the not-available hatch, period and source into the file, so it stands on its own outside the site.

## 9. School receipts and the state share

1. Money received is what each district reported in its Annual Financial Report from 2018-19 on, for the taxpayer-supported funds (general, depreciation, employee benefit, contingency, bond, special building, qualified capital purpose, cooperative).
2. NDE's standard state share is state sources over the four General Fund receipt totals, as reported.
3. "Credits counted as local" moves property tax credits (03131) and homestead exemption reimbursement (03130) paid by the state back to local, since both pay part of a tax the school board levies.
4. The LB 1107 income tax credit claimed against school taxes, booked by districts as local taxes, is moved to state, split by each district's property tax receipts outside the bond fund (an estimate).
5. Federal money is shown but kept out of the state share.
6. Tax year 2023 is LB 34's missing year. Its school taxes were paid in 2024 and claimed in income tax year 2024, when the credit covers community college taxes only. The School District Property Tax Relief Credit starts with tax year 2024 statements. So school taxes levied in 2023 and paid after Jan. 2, 2024 got neither credit, and the LB 1107 school credit for 2023-24 is $0 by rule, not missing data. It is not zero school relief, since the Property Tax Credit Act credit still applied. 2023 taxes paid by Jan. 2, 2024 could claim the old credit in income tax year 2023, and they are counted with tax year 2022.
7. The Statewide picture splits the rise in the reported state share into credits, homestead reimbursement and all other state money. General Fund homestead reimbursement is not published on its own (the bundle's homestead figure covers all funds), so it is the gap between the two shares, in dollars, less credits. The three parts add to the rise (`test_statewide_picture`).

## 10. Operating spending

Source: `school_spending.csv` and `school_reserves.csv` from the pipeline (`config/afr_spending.yaml`, `pipeline/afr_spending.py`, `pipeline/indicators_spending.py`), checked by the audit (`audit/transforms/45_spending.sql`).

1. Operating spending is General Fund adjusted current expense as NDE defines it for 2024-25 (01-2-20200-000): school-age instruction, support, administration, buildings, transportation and transfers to the nutrition and activities funds, less tuition paid to others, transportation bought from another district and capital outlay. Federal programs are left out; NDE's per pupil cost adds them and a 3% building allowance, so it runs about 20% higher and ranks systems almost the same way.
2. One definition for every year. Before 2022-23 NDE counted some lines it no longer counts (buildings in plant operation, tuition in special education). The site applies the 2024-25 definition to every year, so a change in NDE's definition never shows as a change in spending. Retired account codes are read as their 2024-25 successors. Rebuilt with NDE's own rules for each year, the lines reproduce NDE's published total within $1 for 99% of districts from 2019-20 and 94% in 2018-19; the rest is single-district coding.
3. Categories follow the function code. Special education gathers special education instruction with the special education lines of related services and transportation. Administration on measure pages is district administration, school administration and business services together, because small districts often book principals' work under general administration.
4. Per student means per average daily membership (ADM) of the same school year, as in NDE's per pupil cost. Teacher pay per teacher divides salaries and benefits of teachers in instruction functions by the teacher FTE the system reported to NDE for the same year.
5. Reserves are year-end cash, on hand and at the county treasurer, of funds 01 to 04 (General, depreciation, employee benefit, contingency), in months of operating spending. Year-end cash carries the first months of the next year, before spring property tax payments.
6. Fixed costs. Administration, buildings and transportation per student fall as systems grow, because much of each is a fixed cost spread over more students. The Relationships tab explains that pattern by mechanism; it is not tested as a finding.
7. Statewide figures add every district that filed, merged or not, over the same districts' ADM.

## 11. The state budget

Source: the Legislative Fiscal Office's General Fund financial status sheets and budget reports, through the pipeline (`sources/lfo_budget/` in `nebraska-economy`), read on the site by `scripts/atlas/overview.py`, `statement.py` and `story.py`.

1. One status for the current year. Every page that shows the current fiscal year uses the Fiscal Office's latest status sheet, named with its date wherever its figures appear. Closed years use the last printed actuals. When a new status is posted, every page moves to it in the same build.
2. The ledger statement is the status sheet as one column: unobligated beginning balance, plus net receipts, minus transfers out, plus transfers in from the Cash Reserve, minus appropriations under current law, equals the ending balance; the ending balance minus the 3% minimum reserve (Neb. Rev. Stat. 81-125.01) is the gap. The lines must add to the printed ending balance and gap within $0.2M, the rounding of the sheet, or the build stops (`statement.check()`).
3. Two ways money leaves. An appropriation is spending a budget bill authorizes for a department. A cash transfer is money a law moves to another fund. The status sheet subtracts transfers from revenue; the Ledger counts them as money out and shows both counts wherever the count changes the answer.
4. Current law first. The gap leads with current law. Agency requests that are not yet law are shown on the next line, never folded into the headline figure.
5. How we got here splits the change in the yearly balance (net revenues minus appropriations) between two years into receipts, transfers out, appropriations and one-time items, per resident in FY2025-26 dollars. Real dollars use BEA's state and local government price index; CPI-U is kept as a check. The four parts add to the change.
6. What each bill moves. Each bill is tagged with the statement line it changes, from its latest readable fiscal note. Revenue: its General Fund revenue cells are not zero. Appropriations: its General Fund expenditure cells are not zero. Transfers: its title moves money between funds. A bill can carry more than one tag. `registry/bill_lines.csv` replaces the rule for a bill, with the reason written beside it.
7. Fiscal notes are never added up. A note prices one bill as drafted when it was written, bills overlap, and most never pass. Each amount is shown for its bill with the date of its note; the Fiscal Office's status carries the official total of what passed.
8. While a session is open, bill lists show bills still moving, ranked by the size of their General Fund effect. After the end-of-session motion that postpones every pending bill, they show the new laws.
9. Latest lists dated facts from `registry/updates.csv`, each linked to the page that holds its numbers, newest first.

## Open items for v2

None. Closed November 25, 2026:

- The percent-change floor is rule 8.5.
- Tier figures in Findings follow rule 1.1: every tier change it quotes equals its counties' summed levels (`test_tier_changes_sum_counts_first`), and none matches the median county. v2 shows no median county in Findings, so v1's "median county" note has no counterpart. Medians appear only on profile tiles, labeled "Median".
