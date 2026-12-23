# advisor-whitespace-map

Where do high-income households live around New York City, and where do small independent advisers who serve individuals actually sit? This repo joins three free public datasets at the ZIP level to answer that, and ranks NY ZIPs by high-income tax returns per nearby small retail RIA.

Built as an independent side project with FINNY in mind. Not affiliated with FINNY.

## Context

[FINNY](https://www.finny.com/) (YC S24, New York) is an AI growth engine for financial advisors. Per its [YC page](https://www.ycombinator.com/companies/finny-ai), it helps advisors find prospects in their niche, scores how likely each prospect is to convert, and automates outreach and scheduling. InvestmentNews reported a $17M Series A in December 2025.

The question an advisor asks before any prospect scoring is geographic. Which nearby neighborhoods have a lot of people with money to manage and few independent advisers already based there? This repo is a small, transparent version of that layer, built only from public data.

## Data

| Source | What it gives | Vintage |
|---|---|---|
| [IRS SOI ZIP code data](https://www.irs.gov/statistics/soi-tax-stats-individual-income-tax-statistics-zip-code-data-soi) (`22zpallagi.csv`) | returns by AGI bracket per ZIP, plus dividends (A00600) and capital gains (A01000) | tax year 2022 |
| [SEC Form ADV registered adviser roster](https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers) (`ia120126.zip`) | every SEC-registered adviser's main office ZIP, branch count, and client counts by type (Item 5.D) | 2026-12-01 |
| [Census 2023 ZCTA Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) | ZIP centroid latitude and longitude | 2023 |

All three are US government public data. Raw files are not committed (the IRS file is 216 MB). `fetch_data.sh` downloads them. Only ZIP-level aggregates are committed, never per-firm rows.

## Definitions

- **High-income return**: a 2022 return with AGI of $200,000 or more (IRS `agi_stub` 6).
- **Portfolio income**: dividends plus capital gains on those $200k+ returns, a rough proxy for investable assets.
- **Small retail RIA**: an SEC-registered adviser with at least one individual or high net worth client (Item 5.D(a)(1) or 5.D(b)(1) above zero) and at most 2 offices besides its main office. This is the solo or small independent adviser, and its main office ZIP is a fair stand-in for where it works. Big multi-branch firms are excluded because the roster credits all their branches to one HQ ZIP.
- **NYC metro**: ZIP centroids within 30 miles of Times Square (10036).
- **Whitespace ratio**: $200k+ returns within 5 miles of a ZIP divided by (small retail RIAs within 5 miles + 1). The +1 keeps ZIPs with zero advisers finite.

## Results

Across <!--num:metro_zips-->564<!--/num--> NYC-metro ZIPs there are <!--num:metro_returns_200k-->829540<!--/num--> returns with AGI of $200k+ and <!--num:metro_small_retail_rias-->599<!--/num--> small retail RIAs (out of <!--num:metro_rias_all-->2525<!--/num--> SEC-registered advisers of any kind headquartered there).

**Small advisers cluster where wealthy people work, not where they live.** The 10 ZIPs that host the most small retail RIAs (mostly Midtown and Lower Manhattan, plus Greenwich, Garden City, and Red Bank) hold <!--num:top10_host_zips_share_of_small_retail_rias_pct-->42.4<!--/num-->% of them but only <!--num:top10_host_zips_share_of_returns_200k_pct-->5.4<!--/num-->% of the metro's $200k+ returns and <!--num:top10_host_zips_share_of_portfolio_income_pct-->16.1<!--/num-->% of their portfolio income.

**Most high earners live in a ZIP with no small adviser based there.** Among <!--num:candidate_zips-->208<!--/num--> NY ZIPs with at least 500 high-income returns and full 5-mile coverage inside the metro, <!--num:candidate_zips_with_no_small_retail_ria-->145<!--/num--> have no small retail RIA headquartered in the ZIP. Those ZIPs hold <!--num:candidate_returns_200k_in_zips_with_no_small_retail_ria_pct-->53.0<!--/num-->% of the group's $200k+ returns.

Scarsdale (<!--num:example_zip-->10583<!--/num-->) is the clearest single case. It had <!--num:example_returns_200k-->8370<!--/num--> returns over $200k with $<!--num:example_portfolio_income_200k_musd-->2511.7<!--/num-->M of dividends and capital gains on them, and <!--num:example_small_retail_rias_in_zip-->0<!--/num--> small retail RIAs based in the ZIP.

**Ranking.** The median NY ZIP in the group has <!--num:median_returns_200k_per_small_ria_within_radius-->1857.5<!--/num--> high-income returns per small retail RIA within 5 miles. The top ZIP, <!--num:top_whitespace_zip-->11414<!--/num--> (Howard Beach), has <!--num:top_whitespace_ratio-->23300.0<!--/num-->. The top 10 have a median of <!--num:top10_median_ratio-->14375.0<!--/num-->, close to 8 times the median. They are outer Queens, south Brooklyn, the east Bronx, and southern Westchester (Yonkers and Hastings-on-Hudson). See `results/top10_whitespace.csv` and the full table in `results/nyc_metro_zips.csv`.

Read that as "far from where independent advisers set up shop", not "nobody advises these households". Wirehouse and bank branches are not counted here (see limits).

## How to run

```sh
./fetch_data.sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python whitespace.py build              # writes results/
.venv/bin/python whitespace.py near 10583 --radius 5   # ZIPs around one ZIP
.venv/bin/python -m pytest -q                     # unit tests + README-vs-results check
```

`tests/test_readme_numbers.py` fails if any tagged number in this README drifts from `results/summary.json`.

## How it could plug in

A prospecting tool could use this as a territory prior. For an advisor in ZIP X, weight prospects by how under-covered their home ZIP is, or suggest seminar and event locations in the highest-ratio ZIPs within driving distance. The same join works for any metro by changing the center ZIP.

## Limits

- **Registration rules differ by state.** Small advisers (generally under $100M AUM) register with their state instead of the SEC, except in New York, which does not examine advisers, so NY advisers with $25M to $100M register with the SEC. NJ and CT keep those mid-size advisers state-registered, so this roster undercounts small RIAs there. That is why the ranking only uses NY ZIPs. Adding state registration data would fix it.
- **Main office only.** One ZIP per firm. Small firms with 1 or 2 branches still have those branches credited to the HQ.
- **No broker-dealer or bank branches.** Wirehouse advisors, bank wealth teams, and dual registrants working out of a BD branch are not in this file.
- **Where advisers sit is not where clients are.** Many Manhattan advisers serve suburban clients. The finding is about physical presence, which matters for local prospecting and events, not total coverage.
- **Income is not wealth.** $200k+ AGI and portfolio income are proxies. Retirees with large assets and modest AGI are missed.
- **Vintage gap.** IRS data is 2022 and the adviser roster is 2026. IRS rounds counts and suppresses tiny cells.
- ZIP centroids and straight-line distance stand in for real travel time.
