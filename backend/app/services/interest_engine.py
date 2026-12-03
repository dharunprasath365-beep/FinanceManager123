"""Deterministic loan interest + schedule engine.

Pure functions: no database, no floats. All money is ``Decimal`` quantized to
``0.01`` (paise) with ``ROUND_HALF_UP``. Totals are made exact by letting the
final installment absorb rounding residue.

Interest methods
----------------
``flat``             total_interest = principal * rate/100 * weeks  (rate per week)
                     principal and interest are each spread equally; last line
                     absorbs residue so every column totals exactly.
``reducing_balance`` equal principal component each week; weekly interest =
                     outstanding_balance * rate/100; weekly payment varies;
                     last principal line absorbs residue so total principal
                     equals principal exactly.

Due dates
---------
Calendar weekly from ``disbursement_date``: installment k due on
``disbursement + 7*k`` days. No weekend/holiday shifting (per documented rule).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
HUNDRED = Decimal("100")
DAYS_PER_WEEK = 7

INTEREST_METHODS = ("flat", "reducing_balance")


def round_money(value: Decimal) -> Decimal:
    """Quantize to paise (2 decimals), rounding half up."""

    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money_str(value: Decimal) -> str:
    """Fixed 2-decimal string form for API output (no float)."""

    return format(round_money(Decimal(value)), ".2f")


@dataclass(frozen=True)
class InstallmentLine:
    installment_number: int
    due_date: date
    principal_amount: Decimal
    interest_amount: Decimal
    total_amount: Decimal


@dataclass(frozen=True)
class Schedule:
    interest_method: str
    principal: Decimal
    weekly_interest_rate: Decimal
    duration_weeks: int
    total_interest: Decimal
    total_payable: Decimal
    installments: list[InstallmentLine]


def _split_total(total: Decimal, parts: int) -> list[Decimal]:
    """Split ``total`` into ``parts`` 2-dp values that sum exactly to ``total``.

    Equal shares are rounded; the final element absorbs any residue.
    """

    if parts < 1:
        raise ValueError("parts must be >= 1")
    total = round_money(total)
    share = round_money(total / parts)
    lines = [share] * (parts - 1)
    lines.append(total - share * (parts - 1))
    # Re-quantize the final element (subtraction can leave >2dp) while keeping sum.
    lines[-1] = round_money(lines[-1])
    drift = total - sum(lines)
    lines[-1] = round_money(lines[-1] + drift)
    return lines


def calculate_schedule(
    *,
    principal: Decimal,
    weekly_interest_rate: Decimal,
    duration_weeks: int,
    interest_method: str,
    disbursement_date: date,
) -> Schedule:
    """Compute totals and per-installment schedule. No I/O, no floats."""

    principal = round_money(Decimal(principal))
    rate = Decimal(weekly_interest_rate)
    weeks = int(duration_weeks)

    if principal <= 0:
        raise ValueError("principal must be positive")
    if rate < 0:
        raise ValueError("weekly_interest_rate cannot be negative")
    if weeks < 1:
        raise ValueError("duration_weeks must be >= 1")
    if interest_method not in INTEREST_METHODS:
        raise ValueError(f"unknown interest_method: {interest_method}")

    # principal split (equal; last line absorbs residue) — exact sum
    principal_lines = _split_total(principal, weeks)

    interest_lines: list[Decimal] = [Decimal("0.00")] * weeks

    if interest_method == "flat":
        total_interest = round_money(principal * rate / HUNDRED * weeks)
        interest_lines = _split_total(total_interest, weeks)
    else:  # reducing_balance
        outstanding = principal
        total_interest = Decimal("0.00")
        for k in range(weeks):
            interest_k = round_money(outstanding * rate / HUNDRED)
            interest_lines[k] = interest_k
            total_interest += interest_k
            outstanding = round_money(outstanding - principal_lines[k])
        total_interest = round_money(total_interest)

    total_payable = round_money(principal + total_interest)

    installments: list[InstallmentLine] = []
    for k in range(weeks):
        p = principal_lines[k]
        i = interest_lines[k]
        installments.append(
            InstallmentLine(
                installment_number=k + 1,
                due_date=disbursement_date + timedelta(days=DAYS_PER_WEEK * (k + 1)),
                principal_amount=p,
                interest_amount=i,
                total_amount=round_money(p + i),
            )
        )

    return Schedule(
        interest_method=interest_method,
        principal=principal,
        weekly_interest_rate=rate,
        duration_weeks=weeks,
        total_interest=total_interest,
        total_payable=total_payable,
        installments=installments,
    )
