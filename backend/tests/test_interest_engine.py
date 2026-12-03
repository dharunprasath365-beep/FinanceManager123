"""Pure Decimal interest engine tests — no database, no floats."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.interest_engine import calculate_schedule, money_str, round_money

D = Decimal


def totals(sched):
    p = sum((i.principal_amount for i in sched.installments), D("0"))
    i = sum((i.interest_amount for i in sched.installments), D("0"))
    t = sum((i.total_amount for i in sched.installments), D("0"))
    return p, i, t


def test_flat_simple_case() -> None:
    s = calculate_schedule(
        principal=D("1000"),
        weekly_interest_rate=D("1"),
        duration_weeks=10,
        interest_method="flat",
        disbursement_date=date(2026, 1, 5),
    )
    # total_interest = 1000 * 1/100 * 10 = 100
    assert s.total_interest == D("100.00")
    assert s.total_payable == D("1100.00")
    assert len(s.installments) == 10
    assert s.installments[0].principal_amount == D("100.00")
    assert s.installments[0].interest_amount == D("10.00")
    assert s.installments[0].total_amount == D("110.00")


def test_flat_totals_are_exact() -> None:
    s = calculate_schedule(
        principal=D("100"),
        weekly_interest_rate=D("0"),
        duration_weeks=3,
        interest_method="flat",
        disbursement_date=date(2026, 1, 5),
    )
    p, i, t = totals(s)
    assert p == D("100.00")
    assert i == D("0.00")
    assert t == D("100.00") == s.total_payable
    # 100 / 3 -> 33.33 + 33.33 + 33.34
    principals = [x.principal_amount for x in s.installments]
    assert principals == [D("33.33"), D("33.33"), D("33.34")]


def test_flat_rounding_residue_absorbed_in_final_line() -> None:
    s = calculate_schedule(
        principal=D("1000.01"),
        weekly_interest_rate=D("1.5"),
        duration_weeks=7,
        interest_method="flat",
        disbursement_date=date(2026, 1, 5),
    )
    p, i, t = totals(s)
    assert p == D("1000.01")
    assert i == s.total_interest
    assert t == s.total_payable == p + i


def test_reducing_balance_declining_interest() -> None:
    s = calculate_schedule(
        principal=D("1000"),
        weekly_interest_rate=D("1"),
        duration_weeks=3,
        interest_method="reducing_balance",
        disbursement_date=date(2026, 1, 5),
    )
    interests = [x.interest_amount for x in s.installments]
    assert interests == [D("10.00"), D("6.67"), D("3.33")]
    # equal principal, last absorbs
    assert [x.principal_amount for x in s.installments] == [D("333.33"), D("333.33"), D("333.34")]
    p, i, t = totals(s)
    assert p == D("1000.00")
    assert i == s.total_interest == D("20.00")
    assert t == s.total_payable
    # payments vary; first payment highest
    totals_list = [x.total_amount for x in s.installments]
    assert totals_list[0] > totals_list[-1]


def test_zero_interest() -> None:
    s = calculate_schedule(
        principal=D("500"),
        weekly_interest_rate=D("0"),
        duration_weeks=5,
        interest_method="flat",
        disbursement_date=date(2026, 1, 5),
    )
    assert s.total_interest == D("0.00")
    assert s.total_payable == D("500.00")


def test_weekly_due_dates_no_shifting() -> None:
    s = calculate_schedule(
        principal=D("100"),
        weekly_interest_rate=D("0"),
        duration_weeks=3,
        interest_method="flat",
        disbursement_date=date(2026, 1, 3),  # a Saturday
    )
    due = [x.due_date for x in s.installments]
    assert due == [date(2026, 1, 10), date(2026, 1, 17), date(2026, 1, 24)]


def test_installment_numbers_are_one_based() -> None:
    s = calculate_schedule(
        principal=D("100"),
        weekly_interest_rate=D("0"),
        duration_weeks=4,
        interest_method="flat",
        disbursement_date=date(2026, 1, 5),
    )
    assert [x.installment_number for x in s.installments] == [1, 2, 3, 4]


def test_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        calculate_schedule(
            principal=D("0"),
            weekly_interest_rate=D("1"),
            duration_weeks=1,
            interest_method="flat",
            disbursement_date=date(2026, 1, 5),
        )
    with pytest.raises(ValueError):
        calculate_schedule(
            principal=D("100"),
            weekly_interest_rate=D("-1"),
            duration_weeks=1,
            interest_method="flat",
            disbursement_date=date(2026, 1, 5),
        )
    with pytest.raises(ValueError):
        calculate_schedule(
            principal=D("100"),
            weekly_interest_rate=D("1"),
            duration_weeks=0,
            interest_method="flat",
            disbursement_date=date(2026, 1, 5),
        )
    with pytest.raises(ValueError):
        calculate_schedule(
            principal=D("100"),
            weekly_interest_rate=D("1"),
            duration_weeks=1,
            interest_method="compound",
            disbursement_date=date(2026, 1, 5),
        )


def test_money_helpers() -> None:
    assert round_money(D("1.005")) == D("1.01")  # half up
    assert round_money(D("1.004")) == D("1.00")
    assert money_str(D("2")) == "2.00"
    assert money_str(D("100.5")) == "100.50"
