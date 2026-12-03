"""Pure allocation engine tests."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.allocation_engine import ManualAllocation, PendingInstallment, allocate

D = Decimal


def pend(n: int, due: str, outstanding: str, id: str | None = None) -> PendingInstallment:
    return PendingInstallment(
        id=id or f"i{n}",
        due_date=date.fromisoformat(due),
        installment_number=n,
        outstanding_amount=D(outstanding),
    )


def test_oldest_first_across_all_pending_including_future() -> None:
    pool = [
        pend(1, "2026-01-12", "110"),
        pend(2, "2026-01-19", "110"),
        pend(3, "2026-01-26", "110"),
    ]
    r = allocate(
        pending=pool, amount=D("250"), policy="oldest_first", payment_date=date(2026, 1, 12)
    )
    # pay 110 + 110 + 30
    assert r.allocations == [("i1", D("110")), ("i2", D("110")), ("i3", D("30"))]
    assert r.paid_total == D("250")
    assert r.advance == D("0.00")


def test_oldest_first_excess_becomes_advance() -> None:
    pool = [pend(1, "2026-01-12", "110"), pend(2, "2026-01-19", "110")]
    r = allocate(
        pending=pool, amount=D("500"), policy="oldest_first", payment_date=date(2026, 1, 12)
    )
    assert r.paid_total == D("220")
    assert r.advance == D("280.00")


def test_current_first_puts_currently_due_first() -> None:
    pool = [
        pend(1, "2026-01-05", "100"),
        pend(2, "2026-01-12", "100"),
        pend(3, "2026-01-19", "100"),
    ]
    # paying on 2026-01-12, currently-due are #1 (overdue) and #2 (today); #1 oldest first then #2
    r = allocate(
        pending=pool, amount=D("150"), policy="current_first", payment_date=date(2026, 1, 12)
    )
    assert r.allocations == [("i1", D("100")), ("i2", D("50"))]


def test_partial_payment() -> None:
    pool = [pend(1, "2026-01-12", "110")]
    r = allocate(
        pending=pool, amount=D("50"), policy="oldest_first", payment_date=date(2026, 1, 12)
    )
    assert r.allocations == [("i1", D("50"))]
    assert r.advance == D("0.00")


def test_manual_allocation() -> None:
    pool = [pend(1, "2026-01-12", "110"), pend(2, "2026-01-19", "110")]
    r = allocate(
        pending=pool,
        amount=D("100"),
        policy="manual",
        payment_date=date(2026, 1, 12),
        manual=[
            ManualAllocation(installment_id="i2", amount=D("60")),
            ManualAllocation(installment_id="i1", amount=D("40")),
        ],
    )
    assert dict(r.allocations) == {"i2": D("60"), "i1": D("40")}
    assert r.advance == D("0.00")


def test_manual_remainder_to_advance_and_validation() -> None:
    pool = [pend(1, "2026-01-12", "110")]
    r = allocate(
        pending=pool,
        amount=D("100"),
        policy="manual",
        payment_date=date(2026, 1, 12),
        manual=[ManualAllocation(installment_id="i1", amount=D("60"))],
    )
    assert r.advance == D("40.00")
    with pytest.raises(ValueError):
        allocate(
            pending=pool,
            amount=D("100"),
            policy="manual",
            payment_date=date(2026, 1, 12),
            manual=[ManualAllocation(installment_id="i1", amount=D("200"))],
        )
    with pytest.raises(ValueError):
        allocate(
            pending=pool,
            amount=D("50"),
            policy="manual",
            payment_date=date(2026, 1, 12),
            manual=[ManualAllocation(installment_id="i1", amount=D("60"))],
        )
    with pytest.raises(ValueError):
        allocate(
            pending=pool,
            amount=D("100"),
            policy="manual",
            payment_date=date(2026, 1, 12),
            manual=[ManualAllocation(installment_id="nope", amount=D("10"))],
        )


def test_invalid_policy_and_amount() -> None:
    pool = [pend(1, "2026-01-12", "110")]
    with pytest.raises(ValueError):
        allocate(pending=pool, amount=D("0"), policy="oldest_first", payment_date=date(2026, 1, 12))
    with pytest.raises(ValueError):
        allocate(pending=pool, amount=D("10"), policy="bogus", payment_date=date(2026, 1, 12))
