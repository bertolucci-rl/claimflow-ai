"""Pure XCU arithmetic. This function never grants decision authority."""

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext

from app.domain.types import SafetyError
from app.domain.values import CENT, decimal_value


@dataclass(frozen=True, slots=True)
class CalculationInput:
    amount_paid: Decimal
    item_cap: Decimal
    copay_rate: Decimal
    annual_cap: Decimal
    used_allowance: Decimal
    currency: str = "XCU"
    rounding: str = ROUND_HALF_EVEN

    def __post_init__(self) -> None:
        if any(
            not isinstance(value, Decimal)
            for value in (
                self.amount_paid,
                self.item_cap,
                self.copay_rate,
                self.annual_cap,
                self.used_allowance,
            )
        ):
            raise SafetyError("Calculation domain inputs must already be Decimal")
        for value in (self.amount_paid, self.item_cap, self.annual_cap, self.used_allowance):
            decimal_value(value, money=True)
        decimal_value(self.copay_rate)
        if self.copay_rate > 1 or self.currency != "XCU" or self.rounding != ROUND_HALF_EVEN:
            raise SafetyError("Unsupported financial policy")


@dataclass(frozen=True, slots=True)
class CalculationTrace:
    inputs: CalculationInput
    eligible_amount: Decimal
    item_reduction: Decimal
    copay_reduction: Decimal
    after_copay: Decimal
    annual_reduction: Decimal
    allowance_before: Decimal
    allowance_after: Decimal
    final_amount: Decimal
    limited_by_item: bool
    limited_by_allowance: bool


def calculate(inputs: CalculationInput) -> CalculationTrace:
    if type(inputs) is not CalculationInput:
        raise SafetyError("Calculation requires validated numerical inputs")
    inputs.__post_init__()
    with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)) as context:
        context.prec = 40  # Exceeds the bounded input domain; independent of ambient precision.
        eligible = min(inputs.amount_paid, inputs.item_cap)
        net = eligible * (Decimal(1) - inputs.copay_rate)
        remaining = max(Decimal(0), inputs.annual_cap - inputs.used_allowance)
        final = min(net, remaining).quantize(CENT, rounding=ROUND_HALF_EVEN)
        return CalculationTrace(
            inputs,
            eligible,
            inputs.amount_paid - eligible,
            eligible - net,
            net,
            max(Decimal(0), net - remaining),
            remaining,
            remaining - final,
            final,
            inputs.amount_paid > inputs.item_cap,
            net > remaining,
        )
