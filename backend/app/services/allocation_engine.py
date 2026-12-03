"""Payment allocation engine. Pure Decimal, no DB.

Given pending installments and a payment amount, decide which installments to
pay. Policy names match README §5. ``pending`` items must expose:
``id``, ``due_date``, ``installment_number``, ``outstanding_amount`` (Decimal).

Documented semantics (concrete; see README Stage 6):
- oldest_first (default): ALL pending oldest first (due_date, number);
  excess -> advance; NOT separately auto-applying advance to upcoming.
- current_first: currently-due (due_date <= payment_date) first, then oldest
  (all pending); excess -> advance.
- future_allocate: ALL pending oldest first; excess -> advance; caller then
  auto-applies advance to upcoming installments.
- manual: caller-supplied explicit allocations; cannot over-allocate;
  remainder -> advance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.services.interest_engine import round_money

POLICIES = ("oldest_first", "current_first", "future_allocate", "manual")


@dataclass(frozen=True)
class PendingInstallment:
    id: str
    due_date: date
    installment_number: int
    outstanding_amount: Decimal


@dataclass(frozen=True)
class ManualAllocation:
    installment_id: str
    amount: Decimal


@dataclass(frozen=True)
class AllocationResult:
    allocations: list[tuple[str, Decimal]]  # (installment_id, amount)
    advance: Decimal  # leftover not allocated to any installment
    paid_total: Decimal  # sum of allocations


def _sorted(items: list[PendingInstallment]) -> list[PendingInstallment]:
    return sorted(items, key=lambda x: (x.due_date, x.installment_number))


def allocate(
    *,
    pending: list[PendingInstallment],
    amount: Decimal,
    policy: str,
    payment_date: date,
    manual: list[ManualAllocation] | None = None,
) -> AllocationResult:
    amount = round_money(Decimal(amount))
    if amount <= 0:
        raise ValueError("payment amount must be positive")
    if policy not in POLICIES:
        raise ValueError(f"unknown allocation policy: {policy}")

    # only positive-outstanding installments are eligible
    pending = [p for p in pending if Decimal(p.outstanding_amount) > 0]

    if policy == "manual":
        return _manual(pending, amount, manual or [])

    if policy == "current_first":
        pool = _sorted(pending)
        # currently-due first, then remaining by due_date
        today = [p for p in pool if p.due_date <= payment_date]
        future = [p for p in pool if p.due_date > payment_date]
        pool = today + future
    else:  # oldest_first or future_allocate
        pool = _sorted(pending)

    return _fill(pool, amount)


def _fill(pool: list[PendingInstallment], amount: Decimal) -> AllocationResult:
    remaining = amount
    allocations: list[tuple[str, Decimal]] = []
    for p in pool:
        if remaining <= 0:
            break
        outstanding = round_money(Decimal(p.outstanding_amount))
        take = min(remaining, outstanding)
        if take > 0:
            allocations.append((p.id, take))
            remaining = round_money(remaining - take)
    allocated = round_money(sum((a for _, a in allocations), Decimal("0")))
    advance = round_money(amount - allocated)
    return AllocationResult(allocations=allocations, advance=advance, paid_total=allocated)


def _manual(
    pending: list[PendingInstallment], amount: Decimal, manual: list[ManualAllocation]
) -> AllocationResult:
    outstanding_by_id = {p.id: round_money(Decimal(p.outstanding_amount)) for p in pending}
    requested = round_money(sum((round_money(Decimal(m.amount)) for m in manual), Decimal("0")))
    if requested > amount:
        raise ValueError("manual allocations exceed payment amount")

    allocations: list[tuple[str, Decimal]] = []
    seen: set[str] = set()
    for m in manual:
        amt = round_money(Decimal(m.amount))
        if amt <= 0:
            continue
        if m.installment_id in seen:
            raise ValueError(f"duplicate manual allocation for installment {m.installment_id}")
        seen.add(m.installment_id)
        if m.installment_id not in outstanding_by_id:
            raise ValueError(f"installment {m.installment_id} is not pending for this loan")
        if amt > outstanding_by_id[m.installment_id]:
            raise ValueError(
                f"manual allocation exceeds outstanding for installment {m.installment_id}"
            )
        allocations.append((m.installment_id, amt))

    allocated = round_money(sum((a for _, a in allocations), Decimal("0")))
    advance = round_money(amount - allocated)
    return AllocationResult(allocations=allocations, advance=advance, paid_total=allocated)
