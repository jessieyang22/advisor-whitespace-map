"""Advisor whitespace map.

Joins IRS SOI ZIP-level income data (tax year 2022) with the SEC Form ADV
registered adviser roster (snapshot 2026-12-01) and Census ZCTA centroids.
For every ZIP it counts high-income tax returns and small retail RIAs within a
radius, then ranks ZIPs by high-income returns per small retail RIA.

Run `python whitespace.py build` to write results/, or
`python whitespace.py near 11201 --radius 5` to look up one ZIP.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
RESULTS = ROOT / "results"

IRS_FILE = RAW / "22zpallagi.csv"
ADV_FILE = RAW / "IA_SEC_-_FIRM_ROSTER_FOIA_DOWNLOAD_-_34704197.CSV"
GAZ_FILE = RAW / "2023_Gaz_zcta_national.txt"

OTHER_OFFICES = "Total number of offices, other than your Principal Office and place of business"
SMALL_MAX_OTHER_OFFICES = 2          # main office plus at most 2 branches
METRO_CENTER_ZIP = "10036"           # Times Square
METRO_RADIUS_MI = 30.0
DEFAULT_RADIUS_MI = 5.0
RANK_STATE = "NY"                    # NJ and CT keep more mid-size RIAs state-registered, see README
EXAMPLE_ZIP = "10583"                 # Scarsdale, NY
MIN_RETURNS_200K = 500               # ignore ZIPs with tiny high-income counts


def zip5(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.extract(r"^(\d{5})")[0]


def to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce").fillna(0)


def load_irs(path: Path = IRS_FILE) -> pd.DataFrame:
    """Per ZIP: all returns, $200k+ returns, and $200k+ dividends + capital gains ($000s)."""
    df = pd.read_csv(path, dtype={"zipcode": str},
                     usecols=["STATE", "zipcode", "agi_stub", "N1", "A00600", "A01000"])
    df["zip"] = df["zipcode"].str.zfill(5)
    df = df[~df["zip"].isin(["00000", "99999"])]
    total = df.groupby("zip")["N1"].sum().rename("returns_all")
    state = df.groupby("zip")["STATE"].first().rename("state")
    hi = df[df["agi_stub"] == 6].groupby("zip").agg(
        returns_200k=("N1", "sum"), div_200k=("A00600", "sum"), capgain_200k=("A01000", "sum"))
    out = pd.concat([total, hi], axis=1).fillna(0).join(state)
    out["portfolio_income_200k_k"] = out["div_200k"] + out["capgain_200k"]
    return out.drop(columns=["div_200k", "capgain_200k"])


def classify_advisers(adv: pd.DataFrame) -> pd.DataFrame:
    """Add zip, serves_individuals, small, small_retail flags to the roster."""
    adv = adv.copy()
    adv = adv[adv["Main Office Country"].fillna("") == "United States"]
    adv["zip"] = zip5(adv["Main Office Postal Code"].fillna(""))
    indiv = to_num(adv["5D(a)(1)"]) + to_num(adv["5D(b)(1)"])
    adv["individual_clients"] = indiv
    adv["hnw_clients"] = to_num(adv["5D(b)(1)"])
    adv["serves_individuals"] = indiv > 0
    adv["small"] = to_num(adv[OTHER_OFFICES]) <= SMALL_MAX_OTHER_OFFICES
    adv["small_retail"] = adv["serves_individuals"] & adv["small"]
    return adv.dropna(subset=["zip"])


def load_adv(path: Path = ADV_FILE) -> pd.DataFrame:
    adv = pd.read_csv(path, encoding="latin-1", dtype=str)
    adv = classify_advisers(adv)
    g = adv.groupby("zip")
    return pd.DataFrame({
        "rias_all": g.size(),
        "rias_retail": g["serves_individuals"].sum(),
        "rias_small_retail": g["small_retail"].sum(),
        "hnw_clients_small_retail": adv[adv["small_retail"]].groupby("zip")["hnw_clients"].sum(),
    }).fillna(0)


def load_gaz(path: Path = GAZ_FILE) -> pd.DataFrame:
    g = pd.read_csv(path, sep="\t", dtype={"GEOID": str})
    g.columns = [c.strip() for c in g.columns]
    return g.rename(columns={"GEOID": "zip", "INTPTLAT": "lat", "INTPTLONG": "lon"})[["zip", "lat", "lon"]].set_index("zip")


def haversine_mi(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(a))


def merge(irs: pd.DataFrame, adv: pd.DataFrame, gaz: pd.DataFrame) -> pd.DataFrame:
    df = gaz.join(irs, how="left").join(adv, how="left")
    num = df.columns.difference(["state"])
    df[num] = df[num].fillna(0)
    df["state"] = df["state"].fillna("")
    return df[(df["returns_all"] > 0) | (df["rias_all"] > 0)]


def radius_sums(df: pd.DataFrame, radius: float) -> pd.DataFrame:
    """For each ZIP, sum demand and supply over all ZIPs whose centroid is within radius miles."""
    lat = df["lat"].to_numpy()
    lon = df["lon"].to_numpy()
    d = haversine_mi(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    w = (d <= radius).astype(float)
    out = df.copy()
    for col in ["returns_200k", "portfolio_income_200k_k", "rias_small_retail", "rias_retail"]:
        out[f"{col}_r"] = w @ df[col].to_numpy()
    out["returns_200k_per_small_ria_r"] = out["returns_200k_r"] / (out["rias_small_retail_r"] + 1)
    out["portfolio_income_k_per_small_ria_r"] = out["portfolio_income_200k_k_r"] / (out["rias_small_retail_r"] + 1)
    return out


def metro(df: pd.DataFrame, center: str = METRO_CENTER_ZIP, radius: float = METRO_RADIUS_MI) -> pd.DataFrame:
    c = df.loc[center]
    d = haversine_mi(c["lat"], c["lon"], df["lat"].to_numpy(), df["lon"].to_numpy())
    out = df[d <= radius].copy()
    out["miles_from_times_sq"] = d[d <= radius]
    return out


def build(radius: float = DEFAULT_RADIUS_MI) -> dict:
    irs, adv, gaz = load_irs(), load_adv(), load_gaz()
    df = merge(irs, adv, gaz)
    m = metro(df)
    m = radius_sums(m, radius)
    RESULTS.mkdir(exist_ok=True)

    tot200 = m["returns_200k"].sum()
    totport = m["portfolio_income_200k_k"].sum()
    totsr = m["rias_small_retail"].sum()

    # concentration: the 10 ZIPs hosting the most small retail RIAs
    top_host = m.sort_values("rias_small_retail", ascending=False).head(10)
    # whitespace ranking among ZIPs with real demand
    cand = m[(m["returns_200k"] >= MIN_RETURNS_200K) & (m["miles_from_times_sq"] <= METRO_RADIUS_MI - radius)
             & (m["state"] == RANK_STATE)].copy()  # full radius coverage, same registration rules
    ranked = cand.sort_values("returns_200k_per_small_ria_r", ascending=False)
    median_ratio = float(cand["returns_200k_per_small_ria_r"].median())
    top10 = ranked.head(10)
    zero_host = cand[cand["rias_small_retail"] == 0]

    cols = ["state", "miles_from_times_sq", "returns_all", "returns_200k", "portfolio_income_200k_k",
            "rias_small_retail", "rias_retail", "rias_all", "returns_200k_r",
            "rias_small_retail_r", "returns_200k_per_small_ria_r", "portfolio_income_k_per_small_ria_r"]
    m[cols].round(1).sort_values("returns_200k_per_small_ria_r", ascending=False).to_csv(RESULTS / "nyc_metro_zips.csv", index_label="zip")
    top10[cols].round(1).to_csv(RESULTS / "top10_whitespace.csv", index_label="zip")

    summary = {
        "irs_tax_year": 2022,
        "adv_snapshot": "2026-12-01",
        "metro_definition": f"ZCTAs within {METRO_RADIUS_MI:.0f} miles of ZIP {METRO_CENTER_ZIP}",
        "radius_miles": radius,
        "small_retail_rule": f"serves individuals (5D(a)(1)+5D(b)(1) > 0) and <= {SMALL_MAX_OTHER_OFFICES} offices besides main office",
        "metro_zips": int(len(m)),
        "metro_returns_200k": int(round(tot200)),
        "metro_small_retail_rias": int(totsr),
        "metro_rias_all": int(m["rias_all"].sum()),
        "top10_host_zips_share_of_small_retail_rias_pct": round(100 * top_host["rias_small_retail"].sum() / totsr, 1),
        "top10_host_zips_share_of_returns_200k_pct": round(100 * top_host["returns_200k"].sum() / tot200, 1),
        "top10_host_zips_share_of_portfolio_income_pct": round(100 * top_host["portfolio_income_200k_k"].sum() / totport, 1),
        "rank_state": RANK_STATE,
        "candidate_zips": int(len(cand)),
        "candidate_zips_with_no_small_retail_ria_within_radius": int((cand["rias_small_retail_r"] == 0).sum()),
        "candidate_zips_with_no_small_retail_ria": int(len(zero_host)),
        "candidate_returns_200k_in_zips_with_no_small_retail_ria_pct": round(100 * zero_host["returns_200k"].sum() / cand["returns_200k"].sum(), 1),
        "median_returns_200k_per_small_ria_within_radius": round(median_ratio, 1),
        "top_whitespace_zip": str(top10.index[0]),
        "top_whitespace_ratio": round(float(top10["returns_200k_per_small_ria_r"].iloc[0]), 1),
        "top10_whitespace_zips": [str(z) for z in top10.index],
        "top10_median_ratio": round(float(top10["returns_200k_per_small_ria_r"].median()), 1),
        "example_zip": EXAMPLE_ZIP,
        "example_returns_200k": int(m.loc[EXAMPLE_ZIP, "returns_200k"]),
        "example_portfolio_income_200k_musd": round(float(m.loc[EXAMPLE_ZIP, "portfolio_income_200k_k"]) / 1000, 1),
        "example_small_retail_rias_in_zip": int(m.loc[EXAMPLE_ZIP, "rias_small_retail"]),
        "example_rias_all_in_zip": int(m.loc[EXAMPLE_ZIP, "rias_all"]),
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def near(zipcode: str, radius: float) -> pd.DataFrame:
    df = merge(load_irs(), load_adv(), load_gaz())
    if zipcode not in df.index:
        raise SystemExit(f"ZIP {zipcode} not found")
    c = df.loc[zipcode]
    d = haversine_mi(c["lat"], c["lon"], df["lat"].to_numpy(), df["lon"].to_numpy())
    sub = df[d <= radius].copy()
    sub["miles"] = d[d <= radius]
    sub["returns_200k_per_small_ria"] = sub["returns_200k"] / (sub["rias_small_retail"] + 1)
    return sub.sort_values("returns_200k", ascending=False)[
        ["miles", "returns_200k", "portfolio_income_200k_k", "rias_small_retail", "returns_200k_per_small_ria"]].round(1)  # ratio uses +1 smoothing


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--radius", type=float, default=DEFAULT_RADIUS_MI)
    n = sp.add_parser("near")
    n.add_argument("zip")
    n.add_argument("--radius", type=float, default=DEFAULT_RADIUS_MI)
    a = p.parse_args()
    if a.cmd == "build":
        print(json.dumps(build(a.radius), indent=2))
    else:
        print(near(a.zip, a.radius).head(25).to_string())


if __name__ == "__main__":
    main()
