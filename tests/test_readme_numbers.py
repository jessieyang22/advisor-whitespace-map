"""Fails if any headline number in README.md differs from results/summary.json."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_matches_summary():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    readme = (ROOT / "README.md").read_text()
    tags = re.findall(r"<!--num:(\w+)-->([^<]+)<!--/num-->", readme)
    assert len(tags) >= 8, "README should tag its headline numbers"
    for key, shown in tags:
        assert key in s, f"unknown key {key}"
        val = s[key]
        if isinstance(val, (int, float)):
            assert float(shown.replace(",", "")) == float(val), f"{key}: README {shown} vs results {val}"
        else:
            assert shown == str(val), f"{key}: README {shown} vs results {val}"
