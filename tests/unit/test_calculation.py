from dataclasses import replace
from decimal import Decimal, localcontext

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.calculation.engine import CalculationInput, calculate
from app.domain.types import SafetyError
from app.domain.values import decimal_value


def inputs(**changes: Decimal) -> CalculationInput:
    base = CalculationInput(
        Decimal("129.65"), Decimal("137.25"), Decimal("0.13"), Decimal("1743.85"), Decimal("0.00")
    )
    return replace(base, **changes)


def test_independent_authored_oracle() -> None:
    result = calculate(inputs())
    assert result.after_copay == Decimal("112.7955")
    assert result.final_amount == Decimal("112.80")
    assert result.allowance_after == Decimal("1631.05")
    assert not result.limited_by_item


@pytest.mark.parametrize(
    "amount,rate,expected",
    [
        ("0.03", "0.5", "0.02"),
        ("0.01", "0.5", "0.00"),
        ("129.65", "0", "129.65"),
        ("129.65", "1", "0.00"),
        ("0.00", "0.13", "0.00"),
    ],
)
def test_rounding_and_zero_boundaries(amount: str, rate: str, expected: str) -> None:
    result = calculate(inputs(amount_paid=Decimal(amount), copay_rate=Decimal(rate)))
    assert result.final_amount == Decimal(expected)


def test_cap_then_copay_then_allowance() -> None:
    result = calculate(inputs(amount_paid=Decimal("163.85"), used_allowance=Decimal("1726.50")))
    assert result.eligible_amount == Decimal("137.25")
    assert result.after_copay == Decimal("119.4075")
    assert result.allowance_before == Decimal("17.35")
    assert result.final_amount == Decimal("17.35")
    assert result.allowance_after == 0
    assert result.limited_by_item and result.limited_by_allowance


def test_excess_history_floor_and_context_independence() -> None:
    with localcontext() as context:
        context.prec = 2
        assert calculate(inputs()).final_amount == Decimal("112.80")
        assert calculate(inputs(used_allowance=Decimal("1744.00"))).final_amount == 0


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-1.00", "1e3", "1.001", "9999999999.00"])
def test_reject_unsafe_money(value: str) -> None:
    with pytest.raises(SafetyError):
        decimal_value(value, money=True)


def test_runtime_float_rejection() -> None:
    with pytest.raises(SafetyError):
        decimal_value(1.3)  # type: ignore[arg-type] -- deliberate untyped boundary attack.
    with pytest.raises(SafetyError):
        calculate(object())  # type: ignore[arg-type] -- no receipt-free numeric object shortcut.
    with pytest.raises(SafetyError):
        inputs(copay_rate=Decimal("1.01"))


# Functional properties, not timing benchmarks; coverage/host load changes execution time.
@settings(deadline=None, derandomize=True)
@given(
    paid=st.integers(0, 999999),
    cap=st.integers(0, 999999),
    allowance=st.integers(0, 999999),
    used=st.integers(0, 999999),
    rate=st.integers(0, 1000),
)
def test_property_financial_bounds_and_monotonic_paid(
    paid: int, cap: int, allowance: int, used: int, rate: int
) -> None:
    unit = Decimal("0.01")
    data = CalculationInput(
        paid * unit, cap * unit, Decimal(rate) / 1000, allowance * unit, used * unit
    )
    result = calculate(data)
    assert Decimal(0) <= result.final_amount <= data.amount_paid
    assert result.final_amount <= max(Decimal(0), data.annual_cap - data.used_allowance)
    assert result.allowance_after >= 0
    assert result.final_amount.as_tuple().exponent == -2
    assert (
        calculate(replace(data, amount_paid=data.amount_paid + unit)).final_amount
        >= result.final_amount
    )
