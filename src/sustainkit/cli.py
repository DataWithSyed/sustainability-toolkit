"""Umbrella command line: ``sustainkit <module> ...``."""

from __future__ import annotations

import argparse
import sys

from sustainkit import __version__
from sustainkit.modules import MODULES


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # materiality keeps its own parser (also installed as the `materiality` command)
    if argv and argv[0] == "materiality":
        from sustainkit.materiality.cli import main as mat_main

        return mat_main(argv[1:])

    from sustainkit.actions.cli import ActionsDataError, add_parser as add_actions
    from sustainkit.checklists.cli import ChecklistError, add_parser as add_checklists
    from sustainkit.circularity.cli import CircularityDataError, add_parser as add_circularity
    from sustainkit.disclosure.cli import DisclosureError, add_parser as add_disclosure
    from sustainkit.energy.cli import MeasureError, MeterDataError, add_parser as add_energy
    from sustainkit.ghg.cli import InventoryError, add_parser as add_ghg
    from sustainkit.governance.cli import GovernanceDataError, add_parser as add_governance
    from sustainkit.ghg.scope3 import Scope3Error
    from sustainkit.impact.cli import ImpactDataError, add_parser as add_impact
    from sustainkit.kpis.cli import KPILogError, add_parser as add_kpis
    from sustainkit.kpis.targets import TargetError
    from sustainkit.regwatch.cli import WatchlistError, add_parser as add_regwatch
    from sustainkit.regwatch.rules import RuleError
    from sustainkit.risk.cli import RiskRegisterError, add_parser as add_risk
    from sustainkit.social.cli import HRDDDataError, add_parser as add_social
    from sustainkit.stakeholders.cli import RegisterError, add_parser as add_stakeholders
    from sustainkit.supplychain.cli import SupplyChainDataError, add_parser as add_supplychain
    from sustainkit.water.cli import WaterDataError, add_parser as add_water

    p = argparse.ArgumentParser(prog="sustainkit", description="Sustainability management toolkit.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("materiality", help="double materiality (run `sustainkit materiality -h`)")
    add_ghg(sub)
    add_stakeholders(sub)
    add_kpis(sub)
    add_checklists(sub)
    add_energy(sub)
    add_risk(sub)
    add_regwatch(sub)
    add_disclosure(sub)
    add_water(sub)
    add_governance(sub)
    add_social(sub)
    add_supplychain(sub)
    add_circularity(sub)
    add_impact(sub)
    add_actions(sub)
    m = sub.add_parser("modules", help="list toolkit modules and their status")
    m.set_defaults(func=lambda a: _modules())
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (InventoryError, RegisterError, KPILogError, Scope3Error, ChecklistError, MeasureError,
            MeterDataError, TargetError, RiskRegisterError, WatchlistError, RuleError, DisclosureError, WaterDataError,
            GovernanceDataError, HRDDDataError, CircularityDataError,
            SupplyChainDataError, ImpactDataError,
            ActionsDataError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


def _modules() -> int:
    w = max(len(n) for n, _, _ in MODULES)
    for name, status, summary in MODULES:
        print(f"{name:<{w}}  {status:<9}  {summary}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
