import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import whitespace as w  # noqa: E402


def test_zip5_handles_zip4_and_junk():
    s = pd.Series(["10286-0001", "08002", " 10017 ", "", "ABC"])
    assert w.zip5(s).tolist()[:3] == ["10286", "08002", "10017"]
    assert w.zip5(s).isna().tolist()[3:] == [True, True]


def test_classify_small_retail():
    adv = pd.DataFrame({
        "Main Office Country": ["United States", "United States", "United States", "Canada"],
        "Main Office Postal Code": ["10017", "10583-1234", "07070", "M5V 2T6"],
        "5D(a)(1)": ["5", "", "0", "9"],
        "5D(b)(1)": ["", "40", "0", "9"],
        w.OTHER_OFFICES: ["0", "7", "1", "0"],
    })
    out = w.classify_advisers(adv)
    assert len(out) == 3  # foreign firm dropped
    assert out["small_retail"].tolist() == [True, False, False]
    assert out["zip"].tolist() == ["10017", "10583", "07070"]
    assert out["hnw_clients"].tolist() == [0, 40, 0]


def test_haversine_known_distance():
    # Times Square to JFK is about 13 miles as the crow flies
    d = w.haversine_mi(40.758, -73.9855, 40.6413, -73.7781)
    assert 12 < d < 14


def test_radius_sums_smoothing():
    df = pd.DataFrame({
        "lat": [40.0, 40.01, 41.0], "lon": [-74.0, -74.0, -74.0],
        "returns_200k": [100.0, 300.0, 50.0], "portfolio_income_200k_k": [1.0, 2.0, 3.0],
        "rias_small_retail": [1.0, 0.0, 0.0], "rias_retail": [1.0, 0.0, 0.0],
    }, index=["a", "b", "c"])
    out = w.radius_sums(df, 5)
    assert out.loc["a", "returns_200k_r"] == 400
    assert out.loc["a", "returns_200k_per_small_ria_r"] == 200  # 400 / (1 + 1)
    assert out.loc["c", "returns_200k_per_small_ria_r"] == 50   # 50 / (0 + 1)
