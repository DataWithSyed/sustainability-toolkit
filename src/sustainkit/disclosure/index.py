"""ESRS disclosure-requirement (DR) index and reporting-completeness tracking.

The bundled index lists the 104 Disclosure Requirements of the first set of ESRS
(Commission Delegated Regulation (EU) 2023/2772, Annex I).  Applicability rules:

* ``always`` - every ESRS 2 DR (ESRS 1 para 29) and the topical DRs related to ESRS 2
  IRO-1 (ESRS 1 para 29, listed in ESRS 2 Appendix C): reported irrespective of the
  outcome of the materiality assessment.
* ``material_topic`` - all other topical DRs: required only when the topical standard
  has at least one material sustainability matter (ESRS 1 para 30).
* ``with_material_topics`` - ESRS 2 Minimum Disclosure Requirements MDR-P/-A/-M/-T.
  They are ESRS 2 content but apply to the policies, actions, metrics and targets of
  material matters; the tool treats them as required whenever at least one topical
  standard is material.  This is a tool simplification, not a rule quoted from ESRS.

Not modelled: datapoint-level materiality of information (ESRS 1 para 31), phase-in
eligibility (ESRS 1 Appendix C - the user records ``omitted_phase_in`` and its basis),
sector-specific standards and entity-specific disclosures.  The register tracks DRs, not
datapoints, and says nothing about whether the content of a disclosure is adequate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import pandas as pd

TOPICAL = ["E1", "E2", "E3", "E4", "E5", "S1", "S2", "S3", "S4", "G1"]
STATUSES = ["reported", "partial", "not_reported", "omitted_phase_in", "not_material"]
APPLICABILITY = ["always", "material_topic", "with_material_topics"]
INDEX_SOURCE = "Commission Delegated Regulation (EU) 2023/2772 (ESRS Set 1), Annex I"
STATUS_ALIASES = {"yes": "reported", "done": "reported", "complete": "reported", "in_progress": "partial",
                  "no": "not_reported", "missing": "not_reported", "open": "not_reported", "": "not_reported",
                  "phase_in": "omitted_phase_in", "phase-in": "omitted_phase_in", "n/a": "not_material",
                  "na": "not_material", "not_applicable": "not_material"}


class DisclosureError(ValueError):
    """Raised for input files that cannot be used; the message lists every problem."""


def index_path() -> Path:
    return Path(str(resources.files("sustainkit.disclosure") / "data" / "esrs_set1_drs.csv"))


def load_index(path: str | Path | None = None) -> pd.DataFrame:
    """Load the DR index (bundled ESRS Set 1 by default, or a user CSV with the same columns)."""
    df = pd.read_csv(path or index_path(), dtype=str, keep_default_na=False)
    need = ["dr_id", "standard", "topic", "code", "title", "applicability"]
    problems = [f"index: missing column '{c}'" for c in need if c not in df.columns]
    if not problems:
        dup = df["dr_id"][df["dr_id"].duplicated()].tolist()
        problems += [f"index: duplicate dr_id '{d}'" for d in dup]
        bad = df.loc[~df["applicability"].isin(APPLICABILITY), "dr_id"].tolist()
        problems += [f"index: dr_id '{d}' has unknown applicability" for d in bad]
    if problems:
        raise DisclosureError("Invalid DR index:\n  - " + "\n  - ".join(problems))
    return df.reset_index(drop=True)


def load_status(path: str | Path, sheet: str | int | None = None) -> pd.DataFrame:
    """Load a status register (CSV or Excel): dr_id, status[, location, owner, note]."""
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        df = pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    elif p.suffix.lower() == ".csv":
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
    else:
        raise DisclosureError(f"Invalid status register:\n  - {p}: unsupported file type '{p.suffix}'")
    df.columns = [str(c).strip().lower() for c in df.columns]
    for c in ["location", "owner", "note"]:
        if c not in df.columns:
            df[c] = ""
    return df


def material_standards_from_scores(scored: pd.DataFrame) -> list[str]:
    """Topical standards with at least one material topic in a ``sustainkit.materiality`` result."""
    if not {"esrs", "material"}.issubset(scored.columns):
        raise DisclosureError("materiality result needs 'esrs' and 'material' columns")
    std = scored.loc[scored["material"].astype(bool), "esrs"].astype(str).str.upper().str.strip()
    return sorted(set(std) & set(TOPICAL), key=TOPICAL.index)


def parse_standards(text: str) -> list[str]:
    out = []
    for tok in re.split(r"[,;\s]+", text or ""):
        tok = tok.strip().upper().replace("ESRS", "").strip()
        if tok:
            out.append(tok)
    return out


def kpi_crossref(index: pd.DataFrame, library: pd.DataFrame | None = None) -> pd.Series:
    """Map each dr_id to the sustainkit.kpis library KPIs tagged with it (semicolon separated)."""
    if library is None:
        from sustainkit.kpis.library import load_library

        library = load_library()
    m: dict[str, list[str]] = {}
    for _, r in library.iterrows():
        for code in re.split(r"[;,/\s]+", str(r.get("esrs", "") or "")):
            if code:
                m.setdefault(code.strip(), []).append(str(r["kpi_id"]))
    return index["dr_id"].map(lambda d: "; ".join(m.get(d, [])))


@dataclass
class DisclosureResult:
    table: pd.DataFrame
    material: list[str]
    warnings: list[str] = field(default_factory=list)
    entity: str = ""

    @property
    def required(self) -> pd.DataFrame:
        return self.table[self.table["required"]]

    def gaps(self) -> pd.DataFrame:
        """Required DRs that are not (fully) reported, mandatory-irrespective ones first."""
        g = self.required[~self.required["status"].isin(["reported"])].copy()
        g["_o"] = (g["applicability"] != "always").astype(int)
        return g.sort_values(["_o", "row"]).drop(columns="_o")

    def summary(self) -> pd.DataFrame:
        t = self.table
        rows = []
        for std, g in t.groupby("standard", sort=False):
            req = g[g["required"]]
            rows.append({
                "standard": std,
                "material": "n/a" if g["topic"].iloc[0] == "ESRS2" else ("yes" if g["topic"].iloc[0] in self.material else "no"),
                "drs": len(g), "required": len(req),
                "reported": int((req["status"] == "reported").sum()),
                "partial": int((req["status"] == "partial").sum()),
                "phase_in": int((req["status"] == "omitted_phase_in").sum()),
                "not_reported": int(req["status"].isin(["not_reported", "not_material"]).sum()),
            })
        s = pd.DataFrame(rows)
        tot = s[["drs", "required", "reported", "partial", "phase_in", "not_reported"]].sum()
        s = pd.concat([s, pd.DataFrame([{"standard": "Total", "material": "", **tot.to_dict()}])], ignore_index=True)
        with pd.option_context("mode.chained_assignment", None):
            s["completeness_pct"] = (100 * s["reported"] / s["required"].where(s["required"] > 0)).round(1)
        return s

    def completeness(self) -> dict:
        req = self.required
        n = len(req)
        rep = int((req["status"] == "reported").sum())
        part = int((req["status"] == "partial").sum())
        ph = int((req["status"] == "omitted_phase_in").sum())
        return {"required": n, "reported": rep, "partial": part, "phase_in": ph,
                "open": n - rep - part - ph,
                "complete_pct": round(100 * rep / n, 1) if n else float("nan"),
                "complete_or_partial_pct": round(100 * (rep + part) / n, 1) if n else float("nan"),
                "complete_or_phase_in_pct": round(100 * (rep + ph) / n, 1) if n else float("nan")}

    def content_index(self) -> pd.DataFrame:
        """DRs reported (fully or partly) and where: the list ESRS 2 IRO-2 asks for."""
        c = self.table[self.table["status"].isin(["reported", "partial"])]
        return c[["dr_id", "standard", "title", "status", "location"]].reset_index(drop=True)

    def to_markdown(self) -> str:
        c = self.completeness()
        lines = [f"# ESRS disclosure index{(' - ' + self.entity) if self.entity else ''}", "",
                 f"Index: {INDEX_SOURCE}. Material topical standards: {', '.join(self.material) or 'none'}.", "",
                 f"Required DRs: {c['required']}; reported {c['reported']} ({c['complete_pct']}%), partial {c['partial']}, "
                 f"phase-in omissions {c['phase_in']}, open {c['open']}.", "", "## Completeness by standard", ""]
        s = self.summary()
        lines.append("| " + " | ".join(s.columns) + " |")
        lines.append("|" + "---|" * len(s.columns))
        for _, r in s.iterrows():
            lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r.values) + " |")
        lines += ["", "## Gaps (required, not fully reported)", ""]
        g = self.gaps()
        if g.empty:
            lines.append("None.")
        else:
            lines += ["| DR | standard | applicability | status | title |", "|---|---|---|---|---|"]
            lines += [f"| {r.dr_id} | {r.standard} | {r.applicability} | {r.status} | {r.title} |" for r in g.itertuples()]
        lines += ["", "## Content index (DRs reported, with location)", ""]
        ci = self.content_index()
        lines += ["| DR | title | status | location |", "|---|---|---|---|"]
        lines += [f"| {r.dr_id} | {r.title} | {r.status} | {r.location or '(missing)'} |" for r in ci.itertuples()]
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "DR-level tracking only: datapoint materiality (ESRS 1 para 31), phase-in eligibility and the "
                  "quality of each disclosure are not checked.", ""]
        return "\n".join(lines)


def assess(status: pd.DataFrame, material: list[str], index: pd.DataFrame | None = None,
           entity: str = "", climate_explanation: str = "", kpis: bool = True) -> DisclosureResult:
    """Join a status register to the DR index and compute what is required and how complete it is.

    Raises DisclosureError listing every structural problem (unknown/duplicate DR ids, bad statuses,
    unknown standards).  Consistency findings that do not stop the run are returned as warnings.
    """
    index = load_index() if index is None else index
    problems: list[str] = []
    material = [m.strip().upper() for m in material]
    material = sorted(set(material), key=lambda m: TOPICAL.index(m) if m in TOPICAL else 99)
    for m in material:
        if m not in TOPICAL:
            problems.append(f"material: unknown topical standard '{m}' (use {', '.join(TOPICAL)})")
    if "dr_id" not in status.columns or "status" not in status.columns:
        problems.append("status register: needs columns 'dr_id' and 'status'")
        raise DisclosureError("Invalid disclosure input:\n  - " + "\n  - ".join(problems))
    st = status.copy()
    for c in ["location", "owner", "note"]:
        if c not in st.columns:
            st[c] = ""
    st[["location", "owner", "note"]] = st[["location", "owner", "note"]].fillna("").astype(str)
    st["dr_id"] = st["dr_id"].astype(str).str.strip()
    st["status"] = st["status"].astype(str).str.strip().str.lower().map(lambda s: STATUS_ALIASES.get(s, s))
    known = set(index["dr_id"])
    for i, r in st.iterrows():
        line = i + 2
        if r["dr_id"] not in known:
            problems.append(f"status row {line}: unknown dr_id '{r['dr_id']}'")
        if r["status"] not in STATUSES:
            problems.append(f"status row {line} ({r['dr_id']}): unknown status '{r['status']}' (use {', '.join(STATUSES)})")
    for d in st["dr_id"][st["dr_id"].duplicated()].unique():
        problems.append(f"status register: dr_id '{d}' appears more than once")
    if problems:
        raise DisclosureError("Invalid disclosure input:\n  - " + "\n  - ".join(problems))

    t = index.copy()
    t["row"] = range(len(t))
    t = t.merge(st[["dr_id", "status", "location", "owner", "note"]], on="dr_id", how="left")
    t["in_register"] = t["status"].notna()
    t[["status", "location", "owner", "note"]] = t[["status", "location", "owner", "note"]].fillna("")
    t.loc[~t["in_register"], "status"] = "not_reported"
    topic_material = t["topic"].isin(material)
    t["required"] = ((t["applicability"] == "always")
                     | ((t["applicability"] == "material_topic") & topic_material)
                     | ((t["applicability"] == "with_material_topics") & bool(material)))
    t["basis"] = t["applicability"].map({"always": "ESRS 1 para 29 (irrespective of materiality)",
                                         "material_topic": "ESRS 1 para 30 (topic material)",
                                         "with_material_topics": "MDR for material matters (tool rule)"})
    t.loc[~t["required"], "basis"] = "not required (topic not material)"
    if kpis:
        t["kpis"] = kpi_crossref(t)

    warnings: list[str] = []
    for r in t.itertuples():
        if r.required and r.status == "not_material":
            why = "is reported irrespective of materiality" if r.applicability == "always" else f"belongs to material standard {r.topic}"
            warnings.append(f"{r.dr_id}: marked not_material but {why}; counted as not reported")
        if r.status in ("reported", "partial") and not r.location:
            warnings.append(f"{r.dr_id}: {r.status} without a location (needed for the content index)")
        if r.status == "omitted_phase_in" and not r.note:
            warnings.append(f"{r.dr_id}: omitted_phase_in without a note naming the phase-in provision")
        if r.status in ("reported", "partial") and not r.required:
            warnings.append(f"{r.dr_id}: {r.status} although {r.topic} is not material (voluntary; check consistency)")
    if "E1" not in material and not climate_explanation.strip():
        warnings.append("E1 climate change is not material: ESRS 1 para 32 requires a detailed explanation of that "
                        "conclusion incl. a forward-looking analysis; none recorded (--climate-explanation)")
    return DisclosureResult(table=t, material=material, warnings=warnings, entity=entity)
