"""Monte-Carlo sensitivity of the materiality classification (v0.13.0).

A topic is material when either the impact or the financial score is at or above
its threshold (ESRS 1's "either" rule). Those scores come from integer 1-5
ratings, a survey blend share and two user-chosen thresholds, none of which
ESRS 1 prescribes numerically (the thresholds and the blend are labelled tool
choices). This module asks how often a topic stays material when those inputs
are shaken.

Two independent channels, both optional:

* **Inputs.** Each numeric rating in the topic table (scale, scope,
  irremediability, impact_likelihood, fin_magnitude, fin_likelihood) and each
  survey rating is perturbed by an independent integer of {-d, ..., +d}
  (default d = 1) and clipped to the legal range: ratings stay in [1, 5]
  (survey: [1, rating_scale]); likelihoods move in steps of 0.1 x d and stay
  in [0, 1]. Actual-impact
  likelihoods stay 1. Human-rights precedence is applied after the draw, as in
  :func:`score`.
* **Settings.** The two thresholds and the two blend shares are drawn uniformly
  from user-chosen ranges around the configured values.

The probability a topic is material is the share of accepted draws in which
that topic is material. The probability it stays in its baseline quadrant, and
the share of draws in which it *crosses* the material / not-material line
relative to the baseline, are also reported. Draws that fail input validation
are discarded and counted; if every draw is discarded, a :class:`ValueError`
is raised.

This is a **sensitivity screen**, not a statistical inference and not a
prescribed ESRS method. ESRS 1 is silent on how to treat rating uncertainty.
The default ranges are tool choices and must be labelled as such.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from sustainkit.materiality.io import MaterialityData
from sustainkit.materiality.schema import ValidationError, check
from sustainkit.materiality.scoring import ScoringConfig, score

RATING_COLS = ("scale", "scope", "irremediability", "fin_magnitude")
LIKELIHOOD_COLS = ("impact_likelihood", "fin_likelihood")
SURVEY_COLS = ("impact_rating", "financial_rating")


@dataclass
class SensitivityConfig:
    """Settings for :func:`run`. All numeric ranges are tool choices."""

    n_draws: int = 1000
    seed: int = 0
    rating_delta: int = 1  # inclusive half-width of the integer shock (0 = leave ratings alone)
    perturb_survey: bool = True
    threshold_lo: float = 2.5
    threshold_hi: float = 3.5
    blend_lo: float = 0.1
    blend_hi: float = 0.5
    perturb_thresholds: bool = True
    perturb_blends: bool = True

    def __post_init__(self) -> None:
        if self.n_draws < 1:
            raise ValueError("n_draws must be >= 1")
        if self.rating_delta < 0:
            raise ValueError("rating_delta must be >= 0")
        if not (0 <= self.threshold_lo <= self.threshold_hi <= 5):
            raise ValueError("threshold range must satisfy 0 <= lo <= hi <= 5")
        if not (0 <= self.blend_lo <= self.blend_hi <= 1):
            raise ValueError("blend range must satisfy 0 <= lo <= hi <= 1")


def _shock_numeric(s: pd.Series, rng: np.random.Generator, delta: int, lo: float, hi: float) -> pd.Series:
    if delta <= 0 or s.isna().all():
        return s
    draw = rng.integers(-delta, delta + 1, size=len(s))
    out = pd.to_numeric(s, errors="coerce") + draw
    return out.clip(lo, hi).where(s.notna(), s)


def _perturb_data(data: MaterialityData, rng: np.random.Generator, cfg: SensitivityConfig,
                  topics: bool = True) -> MaterialityData:
    t = data.topics.copy()
    if topics:
        for c in RATING_COLS:
            if c in t.columns:
                t[c] = _shock_numeric(t[c], rng, cfg.rating_delta, 1.0, 5.0)
        for c in LIKELIHOOD_COLS:
            if c in t.columns:
                t[c] = _shock_numeric(t[c] * 10.0, rng, cfg.rating_delta, 0.0, 10.0) / 10.0
    survey = data.survey
    if cfg.perturb_survey and survey is not None:
        survey = survey.copy()
        lo, hi = 1.0, float(data.rating_scale)
        for c in SURVEY_COLS:
            if c in survey.columns:
                survey[c] = _shock_numeric(survey[c], rng, cfg.rating_delta, lo, hi)
    return MaterialityData(t, survey, data.weights, data.rating_scale, list(data.warnings), data.source)


def _perturb_settings(base: ScoringConfig, rng: np.random.Generator, cfg: SensitivityConfig) -> ScoringConfig:
    it, ft = base.impact_threshold, base.financial_threshold
    bi, bf = base.survey_blend_impact, base.survey_blend_financial
    if cfg.perturb_thresholds:
        it = float(rng.uniform(cfg.threshold_lo, cfg.threshold_hi))
        ft = float(rng.uniform(cfg.threshold_lo, cfg.threshold_hi))
    if cfg.perturb_blends:
        bi = float(rng.uniform(cfg.blend_lo, cfg.blend_hi))
        bf = float(rng.uniform(cfg.blend_lo, cfg.blend_hi))
    return ScoringConfig(impact_threshold=it, financial_threshold=ft, survey_blend_impact=bi,
                         survey_blend_financial=bf, group_weights=dict(base.group_weights),
                         aggregation=base.aggregation, human_rights_precedence=base.human_rights_precedence)


def run(data: MaterialityData, scoring: ScoringConfig | None = None,
        config: SensitivityConfig | None = None, assessed: pd.DataFrame | None = None,
        _only_survey: bool = False) -> dict:
    """Run the Monte-Carlo screen.

    Returns a dict with ``baseline`` (the usual scored table), ``topics`` (one
    row per topic with probabilities and flags), ``n_accepted`` / ``n_rejected``
    and the configs used.
    """
    scoring = scoring or ScoringConfig()
    cfg = config or SensitivityConfig()
    baseline = score(data, scoring, assessed=assessed)
    rng = np.random.default_rng(cfg.seed)
    records: list[pd.DataFrame] = []
    rejected = 0
    for i in range(cfg.n_draws):
        d = _perturb_data(data, rng, cfg, topics=not _only_survey)
        rep = check(d.topics, d.survey, d.weights, rating_scale=d.rating_scale)
        if not rep.ok:
            rejected += 1
            continue
        sc = _perturb_settings(scoring, rng, cfg)
        try:
            out = score(d, sc, assessed=None if assessed is None else assessed)
        except (ValidationError, ValueError):
            rejected += 1
            continue
        records.append(out.set_index("topic_id")[["material", "quadrant", "impact_score", "financial_score"]])
    if not records:
        raise ValueError(f"every one of {cfg.n_draws} draws was rejected; loosen the shocks or fix the inputs")
    acc = len(records)
    mat = pd.concat([r["material"] for r in records], axis=1)
    quad = pd.concat([r["quadrant"] for r in records], axis=1)
    base = baseline.set_index("topic_id")
    se = np.sqrt(mat.mean(axis=1) * (1 - mat.mean(axis=1)) / acc)
    topics = pd.DataFrame({
        "topic": base["topic"],
        "baseline_material": base["material"].astype(bool),
        "baseline_quadrant": base["quadrant"],
        "baseline_impact": base["impact_score"],
        "baseline_financial": base["financial_score"],
        "p_material": mat.mean(axis=1),
        "p_material_se": se,
        "p_same_quadrant": quad.eq(base["quadrant"], axis=0).mean(axis=1),
        "mean_impact": pd.concat([r["impact_score"] for r in records], axis=1).mean(axis=1),
        "mean_financial": pd.concat([r["financial_score"] for r in records], axis=1).mean(axis=1),
    })
    # P(classification differs from the baseline)
    topics["p_crosses"] = mat.ne(base["material"].reindex(mat.index), axis=0).mean(axis=1)
    topics["fragile"] = (topics["p_material"] >= 0.1) & (topics["p_material"] <= 0.9)
    topics = topics.reset_index().rename(columns={"index": "topic_id"})
    topics = topics.sort_values(["fragile", "p_crosses"], ascending=[False, False]).reset_index(drop=True)
    return {
        "baseline": baseline,
        "topics": topics,
        "n_draws": cfg.n_draws,
        "n_accepted": acc,
        "n_rejected": rejected,
        "scoring": scoring,
        "config": cfg,
        "n_fragile": int(topics["fragile"].sum()),
        "n_stable_material": int((topics["p_material"] > 0.9).sum()),
        "n_stable_not": int((topics["p_material"] < 0.1).sum()),
    }


CHANNELS = ("ratings", "survey", "thresholds", "blends")


def drivers(data: MaterialityData, scoring: ScoringConfig | None = None,
            config: SensitivityConfig | None = None) -> pd.DataFrame:
    """One channel at a time: P(material) per topic with only that channel switched on.

    Shows *why* a topic is fragile (its own ratings, the survey, the threshold or
    the blend). Channels: ratings (topic-table ratings and likelihoods), survey
    (survey ratings), thresholds, blends. Columns ``p_<channel>``.
    """
    cfg = config or SensitivityConfig()
    out = None
    for ch in CHANNELS:
        c = SensitivityConfig(
            n_draws=cfg.n_draws, seed=cfg.seed,
            rating_delta=cfg.rating_delta if ch in ("ratings", "survey") else 0,
            perturb_survey=(ch == "survey"),
            threshold_lo=cfg.threshold_lo, threshold_hi=cfg.threshold_hi,
            blend_lo=cfg.blend_lo, blend_hi=cfg.blend_hi,
            perturb_thresholds=(ch == "thresholds"), perturb_blends=(ch == "blends"))
        if ch == "survey":
            # survey only: switch the topic-table shock off but keep the survey shock
            r = _run_survey_only(data, scoring, c)
        else:
            r = run(data, scoring, c)["topics"]
        col = r.set_index("topic_id")["p_material"].rename(f"p_{ch}")
        out = col.to_frame() if out is None else out.join(col)
    return out.reset_index()


def _run_survey_only(data, scoring, c: SensitivityConfig) -> pd.DataFrame:
    if data.survey is None:
        base = score(data, scoring or ScoringConfig())
        return pd.DataFrame({"topic_id": base["topic_id"], "p_material": base["material"].astype(float)})
    stripped = MaterialityData(data.topics, data.survey, data.weights, data.rating_scale, list(data.warnings), data.source)
    return run(stripped, scoring, c, _only_survey=True)["topics"]


def to_markdown(result: dict, title: str = "Materiality sensitivity") -> str:
    t = result["topics"]
    cfg, sc = result["config"], result["scoring"]
    lines = [
        f"# {title}",
        "",
        "Monte-Carlo sensitivity of the material / not-material classification. "
        "This is a **sensitivity screen**, not a statistical inference and not a method prescribed by ESRS 1. "
        "Default shock and threshold ranges are **tool choices**.",
        "",
        f"- Draws: {result['n_accepted']} accepted / {result['n_draws']} requested ({result['n_rejected']} rejected).",
        f"- Rating shock: integer ±{cfg.rating_delta} on 1-5 ratings"
        + (" and on the survey." if cfg.perturb_survey else "."),
        f"- Threshold range: [{cfg.threshold_lo}, {cfg.threshold_hi}] (baseline impact {sc.impact_threshold}, "
        f"financial {sc.financial_threshold})." if cfg.perturb_thresholds else "- Thresholds held at the baseline.",
        f"- Survey-blend range: [{cfg.blend_lo}, {cfg.blend_hi}]." if cfg.perturb_blends else "- Blend shares held at the baseline.",
        f"- Fragile topics (0.1 ≤ P(material) ≤ 0.9): **{result['n_fragile']}**. "
        f"Stable material (P > 0.9): {result['n_stable_material']}. Stable not-material (P < 0.1): {result['n_stable_not']}.",
        "",
        "| topic_id | topic | baseline | P(material) | P(same quadrant) | P(crosses) | fragile |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for _, r in t.iterrows():
        lines.append(
            f"| {r['topic_id']} | {r['topic']} | {r['baseline_quadrant']} / "
            f"{'material' if r['baseline_material'] else 'not material'} | "
            f"{r['p_material']:.2f} | {r['p_same_quadrant']:.2f} | {r['p_crosses']:.2f} | "
            f"{'yes' if r['fragile'] else ''} |"
        )
    lines.append("")
    return "\n".join(lines)


def plot_probability(result: dict, path=None, title: str = "P(material) under input and setting shocks"):
    """Horizontal bars of P(material); the baseline classification is marked."""
    import matplotlib.pyplot as plt

    t = result["topics"].sort_values("p_material")
    fig, ax = plt.subplots(figsize=(8, max(3.2, 0.32 * len(t) + 1.2)))
    colors = ["#c44e52" if f else ("#4c72b0" if m else "#8c8c8c")
              for f, m in zip(t["fragile"], t["baseline_material"])]
    ax.barh(t["topic_id"], t["p_material"], color=colors, xerr=1.96 * t["p_material_se"], capsize=2)
    ax.axvline(0.5, color="k", ls=":", lw=0.8)
    ax.set_xlim(0, 1)
    ax.set_xlabel("P(material)  (Monte-Carlo share; whiskers ≈ 95 % MC sampling interval)")
    ax.set_title(title)
    for i, (_, r) in enumerate(t.iterrows()):
        mark = "●" if r["baseline_material"] else "○"
        ax.text(1.01, i, mark, va="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.text(0.01, 0.005, "● / ○ = baseline material / not material; red = fragile (0.1-0.9); blue = stable material; "
             "grey = stable not material. Tool-choice shocks, not an ESRS method.", fontsize=6.5, color="grey")
    if path is not None:
        fig.savefig(path, dpi=130, bbox_inches="tight")
        plt.close(fig)
    return fig
