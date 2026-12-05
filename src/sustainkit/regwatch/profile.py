"""Company profile for applicability tests, and the EU size class of Directive 2013/34/EU.

A profile is a flat ``key -> value`` mapping, read from a two-column CSV (``key,value``), a JSON
object or a Python dict. Values are typed on load: ``true/false/yes/no`` become booleans, numbers
become floats, and everything else stays a string. Blank values are kept as missing, so rules
reading them evaluate to *unknown*.

``enterprise_size()`` applies the Article 3 categories of Directive 2013/34/EU, using the
thresholds as amended by Commission Delegated Directive (EU) 2023/2775 (financial years
beginning on or after 1 January 2024): micro <= EUR 450 000 balance sheet / EUR 900 000 net
turnover / 10 employees; small <= 5 m / 10 m / 50 (Member States may raise the two monetary limits
up to 7.5 m / 15 m, e.g. ``small_limits=(7.5, 15.0)``); medium <= 25 m / 50 m / 250. A company is in
a class if it does not exceed at least two of the three limits. The directive applies the test
on two consecutive balance sheet dates (Art. 3(10)). This helper looks at one year only, which
is a simplification; pass ``enterprise_size`` explicitly in the profile to override it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

# (balance sheet EUR m, net turnover EUR m, average employees) upper limits per class
SIZE_LIMITS = {"micro": (0.45, 0.9, 10), "small": (5.0, 10.0, 50), "medium": (25.0, 50.0, 250)}
SIZE_CLASSES = ("micro", "small", "medium", "large")


def _typed(v):
    if v is None:
        return None
    if isinstance(v, (bool, int, float)):
        return None if isinstance(v, float) and pd.isna(v) else v
    s = str(v).strip()
    if s == "" or s.lower() == "nan":
        return None
    if s.lower() in ("true", "yes", "y"):
        return True
    if s.lower() in ("false", "no", "n"):
        return False
    try:
        return float(s)
    except ValueError:
        return s


def enterprise_size(balance_sheet_eur_m: float, turnover_eur_m: float, employees: float,
                    small_limits: tuple[float, float] | None = None) -> str:
    """micro / small / medium / large (Directive 2013/34/EU Art. 3, limits as amended by (EU) 2023/2775).

    ``small_limits`` = (balance sheet, turnover) in EUR m for a Member State that uses the higher
    small-undertaking option (at most 7.5 / 15)."""
    vals = (float(balance_sheet_eur_m), float(turnover_eur_m), float(employees))
    limits = dict(SIZE_LIMITS)
    if small_limits is not None:
        bs, to = small_limits
        if bs > 7.5 or to > 15.0:
            raise ValueError("Member State small limits may not exceed EUR 7.5 m / 15 m")
        limits["small"] = (float(bs), float(to), 50)
    for cls in ("micro", "small", "medium"):
        exceeded = sum(v > lim for v, lim in zip(vals, limits[cls]))
        if exceeded < 2:
            return cls
    return "large"


def load_profile(source) -> dict:
    """Load a profile from a dict, a ``key,value`` CSV or a JSON file; add ``enterprise_size`` if derivable."""
    if isinstance(source, dict):
        raw = dict(source)
    else:
        p = Path(source)
        if p.suffix.lower() == ".json":
            raw = json.loads(p.read_text(encoding="utf-8"))
        else:
            df = pd.read_csv(p, comment="#", dtype=str, keep_default_na=False)
            if not {"key", "value"} <= set(df.columns):
                raise ValueError("profile CSV needs the columns key,value")
            raw = dict(zip(df["key"].str.strip(), df["value"]))
    prof = {str(k).strip(): _typed(v) for k, v in raw.items()}
    if prof.get("enterprise_size") is None and all(
            isinstance(prof.get(k), (int, float)) for k in ("balance_sheet_eur_m", "turnover_eur_m", "employees")):
        prof["enterprise_size"] = enterprise_size(prof["balance_sheet_eur_m"], prof["turnover_eur_m"], prof["employees"])
        prof["_enterprise_size_derived"] = True
    if prof.get("enterprise_size") is not None and prof["enterprise_size"] not in SIZE_CLASSES:
        raise ValueError(f"enterprise_size must be one of {SIZE_CLASSES}")
    return prof
