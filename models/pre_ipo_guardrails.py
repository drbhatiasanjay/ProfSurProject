# -*- coding: utf-8 -*-
"""
models/pre_ipo_guardrails.py
============================
Core Numerical Invariants, Safeguards & Financial Routing Guards.
Implements patterns from ZhijingEu/value-investing-tools and gianni04/equity-valuation-toolkit.
"""

from decimal import Decimal, InvalidOperation
from typing import Dict, Any, Optional


class InvalidTimeSeriesError(ValueError):
    """Raised when an un-annualized stub is improperly used in multi-year CAGR calculations."""
    pass


class ValuationSafeguardWarning(UserWarning):
    """Raised when mathematical bounds are clamped to prevent denominator singularities."""
    pass


def to_decimal(val: Any) -> Decimal:
    """Converts input safely to Decimal preserving zero truthiness."""
    if val is None:
        raise ValueError("Cannot convert None to Decimal under fail-closed contract.")
    try:
        return Decimal(str(val))
    except (InvalidOperation, TypeError) as e:
        raise ValueError(f"Invalid numeric input '{val}': {e}")


def compute_compound_annual_growth_rate(
    start_value: Decimal,
    end_value: Decimal,
    years: int,
    start_period_tag: str = "_FY_ANNUAL",
    end_period_tag: str = "_FY_ANNUAL"
) -> Decimal:
    """
    Computes CAGR with strict ZhijingEu period-tag enforcement.
    Blocks calculation if stub or TTM periods are mixed into annual series.
    """
    if start_period_tag != "_FY_ANNUAL" or end_period_tag != "_FY_ANNUAL":
        raise InvalidTimeSeriesError(
            f"CAGR requires strict annual series (_FY_ANNUAL). Found: start={start_period_tag}, end={end_period_tag}"
        )
    if start_value <= Decimal("0"):
        raise ValueError("Initial value must be strictly positive for CAGR calculation.")
    if years <= 0:
        raise ValueError("Number of years must be strictly positive.")

    # (end_val / start_val) ** (1 / years) - 1
    exponent = Decimal("1") / Decimal(str(years))
    # Using float power conversion for fractional exponent then re-casting to Decimal
    ratio = float(end_value / start_value)
    cagr_float = (ratio ** float(exponent)) - 1.0
    return Decimal(str(round(cagr_float, 6)))


def enforce_wacc_safeguards(
    regression_beta: Decimal,
    risk_free_rate: Decimal,
    equity_risk_premium: Decimal,
    cost_of_debt_post_tax: Decimal,
    debt_weight: Decimal,
    equity_weight: Decimal,
    terminal_growth_rate: Decimal,
    gross_debt: Optional[Decimal] = None
) -> Dict[str, Decimal]:
    """
    Applies gianni04 production safeguards:
    - Finite numerical inputs only (rejects NaN and Inf)
    - Non-negative weights and gross debt
    - Beta floor >= 0.50
    - Cost of equity Ke >= Rf + 1.50%
    - Spread (WACC - g) >= 1.00%
    """
    params = {
        "regression_beta": regression_beta,
        "risk_free_rate": risk_free_rate,
        "equity_risk_premium": equity_risk_premium,
        "cost_of_debt_post_tax": cost_of_debt_post_tax,
        "debt_weight": debt_weight,
        "equity_weight": equity_weight,
        "terminal_growth_rate": terminal_growth_rate
    }
    for name, val in params.items():
        if not isinstance(val, Decimal):
            raise TypeError(f"WACC safeguard parameter '{name}' must be Decimal, got {type(val)}")
        if val.is_nan() or val.is_infinite():
            raise ValueError(f"WACC safeguard parameter '{name}' must be finite, got {val}")

    if gross_debt is not None:
        if not isinstance(gross_debt, Decimal):
            raise TypeError(f"gross_debt must be Decimal, got {type(gross_debt)}")
        if gross_debt.is_nan() or gross_debt.is_infinite():
            raise ValueError(f"gross_debt must be finite, got {gross_debt}")
        if gross_debt < Decimal("0"):
            raise ValueError(f"Gross debt cannot be negative, got {gross_debt}")

    if debt_weight < Decimal("0"):
        raise ValueError(f"Debt weight cannot be negative: {debt_weight}")
    if equity_weight < Decimal("0"):
        raise ValueError(f"Equity weight cannot be negative: {equity_weight}")
    if (debt_weight + equity_weight) <= Decimal("0"):
        raise ValueError("Sum of debt and equity weights must be strictly positive.")
    if cost_of_debt_post_tax < Decimal("0"):
        raise ValueError(f"Cost of debt post tax cannot be negative: {cost_of_debt_post_tax}")

    beta_floor = Decimal("0.50")
    ke_spread_floor = Decimal("0.015")  # 150 bps over Rf
    wacc_floor = risk_free_rate + ke_spread_floor  # AGENTS.md Rule 3.6: WACC floor >= Rf + 1.50%
    spread_min = Decimal("0.010")  # 100 bps spread over terminal g

    applied_beta = max(regression_beta, beta_floor)
    raw_ke = risk_free_rate + (applied_beta * equity_risk_premium)
    applied_ke = max(raw_ke, risk_free_rate + ke_spread_floor)

    raw_wacc = (applied_ke * equity_weight) + (cost_of_debt_post_tax * debt_weight)
    wacc = max(raw_wacc, wacc_floor)

    # Denominator check for Gordon Growth Model (WACC - g >= 1.00%)
    if wacc - terminal_growth_rate < spread_min:
        clamped_g = wacc - spread_min
    else:
        clamped_g = terminal_growth_rate

    return {
        "applied_beta": applied_beta,
        "applied_cost_of_equity": applied_ke,
        "raw_wacc": raw_wacc,
        "wacc": wacc,
        "wacc_floor": wacc_floor,
        "clamped_terminal_growth": clamped_g,
        "effective_spread": wacc - clamped_g
    }
