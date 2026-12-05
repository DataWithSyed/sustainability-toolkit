"""Applicability rules: a tiny, safe expression language over a company profile.

Examples::

    employees > 1000 and turnover_eur_m > 450
    cbam_goods_import_t > 50 or imports_hydrogen_or_electricity
    enterprise_size in ['large', 'medium'] and eudr_role in ['operator', 'downstream_operator', 'trader']
    not sells_apparel_footwear

Only names, numbers, strings, booleans, lists, comparisons (== != < <= > >= in, not in), ``and``,
``or`` and ``not`` are allowed (parsed with :mod:`ast`; nothing is executed).

Evaluation is **three-valued** (Kleene logic). A profile key that is missing or blank makes the
comparison ``None`` (unknown) instead of False, so a gap in the profile shows up as
"applicability unknown" and is never silently read as "does not apply". ``False and unknown`` is
False, and ``True or unknown`` is True.
"""

from __future__ import annotations

import ast
import operator
from typing import Any

_CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
        ast.Gt: operator.gt, ast.GtE: operator.ge}


class RuleError(ValueError):
    """Raised for a rule that cannot be parsed or uses a construct outside the rule language."""


def parse_rule(rule: str) -> ast.Expression:
    try:
        tree = ast.parse(str(rule).strip(), mode="eval")
    except SyntaxError as exc:
        raise RuleError(f"cannot parse rule {rule!r}: {exc.msg}") from None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare,
                                 ast.Name, ast.Load, ast.Constant, ast.List, ast.Tuple, ast.In, ast.NotIn,
                                 *_CMP)):
            raise RuleError(f"rule {rule!r} uses {type(node).__name__}, which is not allowed")
        if isinstance(node, ast.UnaryOp) and not isinstance(node.op, ast.Not):
            raise RuleError(f"rule {rule!r}: only 'not' is allowed as a unary operator")
    return tree


def rule_keys(rule: str) -> set[str]:
    """Profile keys a rule reads (``true``/``false`` are literals, not keys)."""
    return {n.id for n in ast.walk(parse_rule(rule)) if isinstance(n, ast.Name) and n.id.lower() not in ("true", "false")}


def _value(node, profile: dict) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_value(e, profile) for e in node.elts]
    if isinstance(node, ast.Name):
        if node.id.lower() in ("true", "false"):
            return node.id.lower() == "true"
        v = profile.get(node.id)
        return None if v is None or (isinstance(v, str) and v.strip() == "") else v
    return _eval(node, profile)


def _eval(node, profile: dict) -> bool | None:
    if isinstance(node, ast.Expression):
        return _eval(node.body, profile)
    if isinstance(node, ast.BoolOp):
        vals = [_eval(v, profile) for v in node.values]
        if isinstance(node.op, ast.And):
            if any(v is False for v in vals):
                return False
            return None if any(v is None for v in vals) else True
        if any(v is True for v in vals):
            return True
        return None if any(v is None for v in vals) else False
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand, profile)
        return None if v is None else not v
    if isinstance(node, ast.Compare):
        left = _value(node.left, profile)
        result: bool | None = True
        for op, comp in zip(node.ops, node.comparators):
            right = _value(comp, profile)
            if left is None or right is None:
                r = None
            elif isinstance(op, (ast.In, ast.NotIn)):
                r = left in right if isinstance(op, ast.In) else left not in right
            else:
                try:
                    r = _CMP[type(op)](left, right)
                except TypeError:
                    raise RuleError(f"cannot compare {left!r} and {right!r}") from None
            if r is False:
                return False
            if r is None:
                result = None
            left = right
        return result
    if isinstance(node, (ast.Name, ast.Constant)):
        v = _value(node, profile)
        return None if v is None else bool(v)
    raise RuleError(f"unsupported node {type(node).__name__}")


def evaluate(rule: str | None, profile: dict) -> bool | None:
    """True (applies), False (does not apply) or None (unknown: a profile value is missing).

    An empty rule means "applies to everyone"."""
    if rule is None or str(rule).strip() == "" or str(rule).strip().lower() == "nan":
        return True
    return _eval(parse_rule(rule), profile)
