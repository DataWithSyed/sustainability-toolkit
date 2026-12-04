"""Sustainability risk register: validation, likelihood x impact scoring, treatment, PESTLE trends.

Concepts and sources
--------------------
* ISO 31000:2018 *Risk management - Guidelines*: risk assessment = identification, analysis and
  evaluation (clause 6.4); risk treatment options (clause 6.5.2) include avoiding the risk, removing
  the source, changing the likelihood or the consequences, sharing the risk and retaining it by
  informed decision. The ``treatment`` column condenses these into ``avoid / reduce / share /
  accept`` (tool choice). ``pursue`` is allowed for opportunities taken on deliberately.
* The consequence/likelihood matrix is one of the techniques described in IEC 31010:2019. Its
  known weaknesses (range compression, ties between very different risks, ordering errors) are set
  out in Cox (2008), "What's wrong with risk matrices?", *Risk Analysis* 28(2), 497-512. This
  module therefore reports the likelihood and impact behind every score and flags score ties
  with different shapes (e.g. 5 x 1 vs 1 x 5) instead of hiding them.
* PESTLE (political, economic, social, technological, legal, environmental) is an environmental
  scanning convention that goes back to Aguilar (1967), *Scanning the Business Environment*. It is
  a classification aid, not a standard.
* Optional climate type follows the TCFD Final Report (June 2017), Table 1: transition risks
  (policy and legal, technology, market, reputation) and physical risks (acute, chronic); ESRS E1
  uses the same split.
* Time horizons follow ESRS 1 para 77 (short = reporting period, medium = up to 5 years, long =
  more than 5 years).

Score = likelihood x impact on a 1..scale rating. The rating bands, the risk-appetite threshold,
the review intervals and the likelihood -> probability map used for the materiality hand-off are
**tool choices**, all overridable in :class:`RiskConfig`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED = ["risk_id", "title", "pestle", "likelihood", "impact"]
OPTIONAL = ["description", "iro_type", "tcfd_type", "time_horizon", "value_chain", "topic_id", "owner", "treatment",
            "residual_likelihood", "residual_impact", "trend", "last_review", "review_days", "notes"]
PESTLE = ("political", "economic", "social", "technological", "legal", "environmental")
PESTLE_ALIASES = {"p": "political", "e": "economic", "s": "social", "t": "technological", "l": "legal",
                  "env": "environmental", "technology": "technological", "tech": "technological",
                  "environment": "environmental", "politics": "political", "economy": "economic"}
TCFD_TYPES = ("transition_policy_legal", "transition_technology", "transition_market", "transition_reputation",
              "physical_acute", "physical_chronic")
TREATMENTS = ("avoid", "reduce", "share", "accept", "pursue")
TRENDS = ("increasing", "stable", "decreasing")
HORIZONS = ("short", "medium", "long")
VALUE_CHAIN = ("upstream", "own_operations", "downstream")
IRO_TYPES = ("risk", "opportunity")
RATINGS = ("low", "medium", "high", "critical")
# Default bands on the 5 x 5 product (tool choice): low 1-4, medium 5-9, high 10-16, critical 20-25.
DEFAULT_BANDS = {"low": 1, "medium": 5, "high": 10, "critical": 20}
DEFAULT_REVIEW_DAYS = {"critical": 30, "high": 90, "medium": 180, "low": 365}
# Likelihood rating -> probability for the materiality IRO hand-off (tool choice, band midpoints of
# a common 5-step scale: rare <10 %, unlikely 10-30 %, possible 30-70 %, likely 70-90 %, almost certain >90 %).
DEFAULT_PROBABILITY = {1: 0.05, 2: 0.2, 3: 0.5, 4: 0.8, 5: 0.95}
DUE_SOON_DAYS = 14


class RiskRegisterError(ValueError):
    """Raised when a risk register fails validation; the message lists every problem."""


@dataclass
class RiskConfig:
    scale: int = 5
    bands: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_BANDS))  # rating -> minimum score
    appetite: float = 9.0              # residual score above this is "above appetite"
    review_days: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_REVIEW_DAYS))
    probability: dict[int, float] = field(default_factory=lambda: dict(DEFAULT_PROBABILITY))

    def __post_init__(self) -> None:
        if self.scale < 2:
            raise ValueError("scale must be >= 2")
        if set(self.bands) != set(RATINGS):
            raise ValueError(f"bands must define exactly {RATINGS}")
        mins = [self.bands[r] for r in RATINGS]
        if mins != sorted(mins) or len(set(mins)) != len(mins):
            raise ValueError("band minimums must increase low < medium < high < critical")
        if self.scale == 5 and self.probability:
            bad = [k for k, p in self.probability.items() if not 0 <= p <= 1]
            if bad:
                raise ValueError(f"probabilities must lie in [0, 1] (ratings {bad})")

    def rating(self, score: float) -> str | None:
        if score is None or pd.isna(score):
            return None
        out = "low"
        for r in RATINGS:
            if score >= self.bands[r]:
                out = r
        return out


def _norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    return out


def _lower(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.lower().str.replace(" ", "_").str.replace("-", "_")


def load_register(path: str | Path, sheet: str | None = None) -> pd.DataFrame:
    """Read a register from CSV or Excel (sheet named like 'risk', else the first)."""
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        xls = pd.ExcelFile(path)
        name = sheet or next((s for s in xls.sheet_names if "risk" in s.lower()), xls.sheet_names[0])
        df = xls.parse(name)
    else:
        df = pd.read_csv(path)
    return _norm_cols(df).dropna(how="all").reset_index(drop=True)


def _pestle(v) -> str | None:
    if v is None or pd.isna(v):
        return None
    k = str(v).strip().lower()
    return PESTLE_ALIASES.get(k, k)


def validate_register(df: pd.DataFrame, scale: int = 5) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Row numbers are spreadsheet rows (header = row 1)."""
    df = _norm_cols(df)
    errors: list[str] = []
    warnings: list[str] = []
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return [f"register: missing required column(s) {missing}"], warnings
    if df.empty:
        return ["register: no rows"], warnings
    for col in ("risk_id", "title"):
        blank = df[col].isna() | (df[col].astype(str).str.strip() == "")
        errors += [f"row {i + 2}: {col} is missing" for i in df.index[blank]]
    ids = df["risk_id"].astype(str).str.strip()
    for n in sorted(ids[ids.duplicated() & df["risk_id"].notna()].unique()):
        errors.append(f"register: duplicate risk_id {n!r}")
    p = df["pestle"].map(_pestle)
    for i in df.index[~p.isin(PESTLE)]:
        errors.append(f"row {i + 2}: pestle {df.at[i, 'pestle']!r} not in {PESTLE}")

    def _rating(col: str, required: bool) -> pd.Series:
        v = pd.to_numeric(df[col], errors="coerce")
        given = df[col].notna()
        for i in df.index[(given | required) & v.isna()]:
            errors.append(f"row {i + 2}: {col} must be a number 1-{scale} (got {df.at[i, col]!r})")
        for i in df.index[v.notna() & ((v < 1) | (v > scale))]:
            errors.append(f"row {i + 2}: {col} {v[i]:g} outside 1-{scale}")
        return v

    lik, imp = _rating("likelihood", True), _rating("impact", True)
    has_res = [c for c in ("residual_likelihood", "residual_impact") if c in df.columns]
    if len(has_res) == 1:
        errors.append(f"register: {has_res[0]} given without its pair (need residual_likelihood and residual_impact)")
    elif has_res:
        rl, ri = _rating("residual_likelihood", False), _rating("residual_impact", False)
        half = rl.notna() ^ ri.notna()
        errors += [f"row {i + 2}: residual_likelihood and residual_impact must both be given or both blank"
                   for i in df.index[half]]
        worse = rl.notna() & ri.notna() & lik.notna() & imp.notna() & (rl * ri > lik * imp)
        warnings += [f"row {i + 2}: residual score {rl[i] * ri[i]:g} above inherent {lik[i] * imp[i]:g} "
                     f"({df.at[i, 'risk_id']}); check the ratings" for i in df.index[worse]]
    for col, allowed in (("iro_type", IRO_TYPES), ("tcfd_type", TCFD_TYPES), ("treatment", TREATMENTS),
                         ("trend", TRENDS)):
        if col in df.columns:
            v = _lower(df[col])
            for i in df.index[v.notna() & ~v.isin(allowed)]:
                errors.append(f"row {i + 2}: {col} {df.at[i, col]!r} not in {allowed}")
    if "time_horizon" in df.columns:
        for i, val in df["time_horizon"].items():
            if pd.notna(val):
                bad = [h for h in _split(val) if h not in HORIZONS]
                if bad:
                    errors.append(f"row {i + 2}: time_horizon {bad} not in {HORIZONS} (ESRS 1 para 77)")
    if "value_chain" in df.columns:
        for i, val in df["value_chain"].items():
            bad = [h for h in _split(val) if h.replace(" ", "_") not in VALUE_CHAIN]
            if bad:
                errors.append(f"row {i + 2}: value_chain {bad} not in {VALUE_CHAIN}")
    if "last_review" in df.columns:
        d = pd.to_datetime(df["last_review"], errors="coerce")
        for i in df.index[df["last_review"].notna() & d.isna()]:
            errors.append(f"row {i + 2}: last_review {df.at[i, 'last_review']!r} is not a date (use YYYY-MM-DD)")
    if "review_days" in df.columns:
        f = pd.to_numeric(df["review_days"], errors="coerce")
        for i in df.index[df["review_days"].notna() & (f.isna() | (f <= 0))]:
            errors.append(f"row {i + 2}: review_days must be a positive number")
    if "owner" not in df.columns:
        warnings.append("no 'owner' column: risks without an accountable owner")
    elif df["owner"].isna().any():
        warnings.append(f"{int(df['owner'].isna().sum())} risk(s) without an owner")
    extra = [c for c in df.columns if c not in REQUIRED + OPTIONAL]
    if extra:
        warnings.append(f"ignored column(s) {extra}")
    return errors, warnings


def _split(v) -> list[str]:
    if v is None or pd.isna(v):
        return []
    return [x.strip().lower() for x in str(v).replace(",", ";").split(";") if x.strip()]


@dataclass
class RiskAssessment:
    table: pd.DataFrame
    config: RiskConfig
    as_of: pd.Timestamp
    warnings: list[str]

    # ---- summaries -------------------------------------------------------------------------
    def rating_counts(self, which: str = "inherent") -> pd.Series:
        col = f"{which}_rating"
        return self.table[col].value_counts().reindex(list(RATINGS)[::-1], fill_value=0)

    def heatmap(self, which: str = "inherent") -> pd.DataFrame:
        """Counts per cell: rows = impact (high to low), columns = likelihood (low to high)."""
        lc, ic = ("likelihood", "impact") if which == "inherent" else ("residual_likelihood", "residual_impact")
        t = self.table.dropna(subset=[lc, ic])
        s = self.config.scale
        grid = pd.crosstab(t[ic].astype(int), t[lc].astype(int)).reindex(index=range(s, 0, -1),
                                                                         columns=range(1, s + 1), fill_value=0)
        grid.index.name, grid.columns.name = "impact", "likelihood"
        return grid

    def pestle_table(self) -> pd.DataFrame:
        """Trend (PESTLE) table: risks per category with scores, trend directions and horizons."""
        t = self.table
        rows = []
        for cat in PESTLE:
            g = t[t["pestle"] == cat]
            if g.empty:
                rows.append({"pestle": cat, "risks": 0})
                continue
            top = g.sort_values(["current_score", "inherent_score"], ascending=False).iloc[0]
            hz = sorted({h for v in g.get("time_horizon", pd.Series(dtype=object)).dropna() for h in _split(v)},
                        key=HORIZONS.index)
            tr = g["trend"].value_counts() if "trend" in g else pd.Series(dtype=int)
            rows.append({
                "pestle": cat, "risks": len(g),
                "mean_inherent": round(float(g["inherent_score"].mean()), 2),
                "mean_current": round(float(g["current_score"].mean()), 2),
                "max_current": float(g["current_score"].max()),
                "top_risk": f"{top['risk_id']} {top['title']}",
                "increasing": int(tr.get("increasing", 0)), "stable": int(tr.get("stable", 0)),
                "decreasing": int(tr.get("decreasing", 0)),
                "above_appetite": int(g["above_appetite"].sum()),
                "horizons": ";".join(hz),
            })
        return pd.DataFrame(rows)

    def score_ties(self) -> pd.DataFrame:
        """Risks sharing a current score but with different (likelihood, impact) shapes (Cox 2008)."""
        t = self.table
        out = []
        for sc, g in t.groupby("current_score"):
            shapes = g.groupby(["current_likelihood", "current_impact"])["risk_id"].apply(list)
            if len(shapes) > 1:
                out.append({"score": sc, "shapes": "; ".join(f"L{int(l)} x I{int(i)}: {', '.join(ids)}"
                                                             for (l, i), ids in shapes.items())})
        return pd.DataFrame(out, columns=["score", "shapes"])

    def top(self, n: int = 10) -> pd.DataFrame:
        cols = ["risk_id", "title", "pestle", "inherent_score", "inherent_rating", "current_score",
                "current_rating", "treatment", "trend", "owner", "above_appetite", "review_status"]
        t = self.table.sort_values(["current_score", "inherent_score", "risk_id"], ascending=[False, False, True])
        return t[[c for c in cols if c in t.columns]].head(n)

    def to_iros(self, value_chain: str = "own_operations", view: str = "current") -> pd.DataFrame:
        """Rows for ``sustainkit.materiality.iro``: one financial IRO per risk with a topic_id.

        fin_magnitude = impact rating; fin_likelihood = likelihood rating mapped through
        ``config.probability`` (tool choice). ``view="current"`` (default) uses residual ratings where
        given, ``view="inherent"`` the ratings before treatment; which one a materiality assessment
        should use is a **tool choice** to state in the methodology (ESRS 1 does not prescribe a
        risk-register mapping). Only defined for a 5-point scale (materiality magnitudes are 0-5).
        Rows without a ``value_chain`` get the ``value_chain`` argument.
        """
        if view not in ("current", "inherent"):
            raise ValueError("view must be 'current' or 'inherent'")
        lc, ic = ("current_likelihood", "current_impact") if view == "current" else ("likelihood", "impact")
        if self.config.scale != 5:
            raise ValueError("to_iros() needs a 5-point scale (materiality magnitudes are 0-5)")
        t = self.table[self.table["topic_id"].notna()] if "topic_id" in self.table else self.table.iloc[0:0]
        hz = t["time_horizon"] if "time_horizon" in t else pd.Series(index=t.index, dtype=object)
        return pd.DataFrame({
            "iro_id": t["risk_id"].astype(str),
            "topic_id": t["topic_id"].astype(str).str.strip(),
            "iro_type": t["iro_type"].fillna("risk") if "iro_type" in t else "risk",
            "description": t["title"],
            "fin_magnitude": t[ic].astype(float),
            "fin_likelihood": t[lc].astype(int).map(self.config.probability),
            "time_horizon": hz.fillna("").map(lambda v: ";".join(_split(v)) if v else None),
            "value_chain": (t["value_chain"].fillna(value_chain).map(lambda v: ";".join(x.replace(" ", "_") for x in _split(v)))
                            if "value_chain" in t else value_chain),
            "owner": t["owner"] if "owner" in t else None,
        }).reset_index(drop=True)

    def to_markdown(self) -> str:
        t = self.table
        c = self.config
        b = c.bands
        res = int(t["has_residual"].sum())
        lines = [
            "# Sustainability risk register", "",
            f"{len(t)} risks. Score = likelihood x impact (1-{c.scale} ratings). Bands (tool choice): "
            f"low < {b['medium']:g} <= medium < {b['high']:g} <= high < {b['critical']:g} <= critical. "
            f"Risk appetite: current score <= {c.appetite:g}. Residual ratings given for {res} of {len(t)} "
            f"risks (others use the inherent rating as current). Review status as of {self.as_of.date()}.", "",
            "| Rating | Inherent | Current |", "|---|---|---|",
        ]
        ri, rc = self.rating_counts("inherent"), self.rating_counts("current")
        lines += [f"| {r} | {ri[r]} | {rc[r]} |" for r in ri.index]
        lines += ["", f"Above appetite after treatment: {int(t['above_appetite'].sum())}. "
                  f"Accepted while above appetite: {int(t['accepted_above_appetite'].sum())}. "
                  f"Reviews overdue: {int((t['review_status'] == 'overdue').sum())}, due soon: "
                  f"{int((t['review_status'] == 'due soon').sum())}, never reviewed: "
                  f"{int((t['review_status'] == 'never reviewed').sum())}.", "",
                  "## Top risks (current score)", "",
                  "| Risk | PESTLE | Inherent | Current | Treatment | Trend | Owner | Review |",
                  "|---|---|---|---|---|---|---|---|"]
        for _, r in self.top(10).iterrows():
            lines.append(f"| {r['risk_id']} {r['title']} | {r['pestle']} | {r['inherent_score']:g} ({r['inherent_rating']}) | "
                         f"{r['current_score']:g} ({r['current_rating']}) | {_s(r.get('treatment'))} | {_s(r.get('trend'))} | "
                         f"{_s(r.get('owner'))} | {r['review_status']} |")
        lines += ["", "## PESTLE trend table", "",
                  "| PESTLE | Risks | Mean inherent | Mean current | Max current | Increasing / stable / decreasing | Above appetite | Horizons | Top risk |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for _, r in self.pestle_table().iterrows():
            if r["risks"] == 0:
                lines.append(f"| {r['pestle']} | 0 | - | - | - | - | - | - | - |")
            else:
                lines.append(f"| {r['pestle']} | {r['risks']} | {r['mean_inherent']:.2f} | {r['mean_current']:.2f} | "
                             f"{r['max_current']:g} | {r['increasing']} / {r['stable']} / {r['decreasing']} | "
                             f"{r['above_appetite']} | {r['horizons']} | {r['top_risk']} |")
        ties = self.score_ties()
        if len(ties):
            lines += ["", "## Score ties with different shapes", "",
                      "Same score, different likelihood x impact (Cox 2008): read the ratings, not just the score.", ""]
            lines += [f"- score {r['score']:g}: {r['shapes']}" for _, r in ties.iterrows()]
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        return "\n".join(lines) + "\n"


def _s(v) -> str:
    return "" if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)


def assess(df: pd.DataFrame, config: RiskConfig | None = None, as_of=None) -> RiskAssessment:
    """Validate and score a register. Raises :class:`RiskRegisterError` listing every problem."""
    cfg = config or RiskConfig()
    errors, warnings = validate_register(df, cfg.scale)
    if errors:
        raise RiskRegisterError("risk register has problems:\n" + "\n".join(f"  - {e}" for e in errors))
    t = _norm_cols(df).copy()
    t["risk_id"] = t["risk_id"].astype(str).str.strip()
    t["pestle"] = t["pestle"].map(_pestle)
    for col in ("iro_type", "tcfd_type", "treatment", "trend"):
        if col in t.columns:
            t[col] = _lower(t[col]).astype(object).where(t[col].notna(), None)
    for col in ("likelihood", "impact", "residual_likelihood", "residual_impact"):
        if col in t.columns:
            t[col] = pd.to_numeric(t[col], errors="coerce")
    t["inherent_score"] = t["likelihood"] * t["impact"]
    t["inherent_rating"] = t["inherent_score"].map(cfg.rating)
    if "residual_likelihood" in t.columns:
        t["has_residual"] = t["residual_likelihood"].notna() & t["residual_impact"].notna()
    else:
        t["has_residual"] = False
        t["residual_likelihood"] = np.nan
        t["residual_impact"] = np.nan
    t["current_likelihood"] = t["residual_likelihood"].where(t["has_residual"], t["likelihood"])
    t["current_impact"] = t["residual_impact"].where(t["has_residual"], t["impact"])
    t["residual_score"] = t["residual_likelihood"] * t["residual_impact"]
    t["current_score"] = t["current_likelihood"] * t["current_impact"]
    t["current_rating"] = t["current_score"].map(cfg.rating)
    t["reduction"] = t["inherent_score"] - t["current_score"]
    is_opp = (t["iro_type"] == "opportunity") if "iro_type" in t.columns else pd.Series(False, index=t.index)
    t["above_appetite"] = (t["current_score"] > cfg.appetite) & ~is_opp  # appetite applies to risks only
    treat = t["treatment"] if "treatment" in t.columns else pd.Series(None, index=t.index, dtype=object)
    t["accepted_above_appetite"] = t["above_appetite"] & (treat == "accept")
    n_acc = int(t["accepted_above_appetite"].sum())
    if n_acc:
        warnings.append(f"{n_acc} risk(s) accepted while above the appetite of {cfg.appetite:g}: "
                        + ", ".join(t.loc[t["accepted_above_appetite"], "risk_id"]) + " (needs an informed decision)")
    untreated = t["above_appetite"] & treat.isna()
    if untreated.any():
        warnings.append("above appetite without a treatment: " + ", ".join(t.loc[untreated, "risk_id"]))
    # review status
    as_of = pd.Timestamp(as_of).normalize() if as_of is not None else pd.Timestamp.today().normalize()
    last = pd.to_datetime(t["last_review"], errors="coerce") if "last_review" in t.columns else pd.Series(pd.NaT, index=t.index)
    days = t["current_rating"].map(cfg.review_days).astype(float)
    if "review_days" in t.columns:
        days = pd.to_numeric(t["review_days"], errors="coerce").fillna(days)
    t["review_interval_days"] = days.astype(int)
    t["next_review"] = last + pd.to_timedelta(days, unit="D")
    delta = (t["next_review"] - as_of).dt.days
    t["review_status"] = np.select([last.isna(), delta < 0, delta <= DUE_SOON_DAYS],
                                   ["never reviewed", "overdue", "due soon"], "ok")
    return RiskAssessment(table=t, config=cfg, as_of=as_of, warnings=warnings)
