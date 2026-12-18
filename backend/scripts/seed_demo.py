"""Seed a clearly-labelled SYNTHETIC demo dataset for customer presentations.

All figures are computed by the REAL interest/allocation engines — no invented
balances and no KYC scores. Demo records have names/notes prefixed ``DEMO`` and
are safe to delete afterwards. The admin password is generated (or supplied via
DEMO_ADMIN_PASSWORD) and printed once; nothing is written to Git.

Usage (after `alembic upgrade head`):
    DEMO_ADMIN_PASSWORD='<strong-password>' python -m scripts.seed_demo
"""

from __future__ import annotations

import os
import secrets
from datetime import date
from decimal import Decimal

from app.core.database import SessionLocal
from app.core.errors import ApiError
from app.models.admin import Admin
from app.schemas.customer import CustomerCreate
from app.schemas.group import GroupCreate
from app.schemas.loan import LoanCreate, LoanSchemeCreate
from app.schemas.transaction import CollectionCreate
from app.services import (
    auth_service,
    collection_service,
    customer_service,
    group_service,
    loan_scheme_service,
    loan_service,
)


def main() -> None:
    password = os.getenv("DEMO_ADMIN_PASSWORD") or secrets.token_urlsafe(18)
    with SessionLocal() as session:
        try:
            admin = auth_service.bootstrap_admin(
                session,
                username="demo",
                email="demo@finance.invalid",
                password=password,
                full_name="Demo Administrator",
            )
        except ApiError:
            admin = session.query(Admin).filter(Admin.username == "demo").one()
            print("Reusing existing demo admin (password unchanged)")

        customers = []
        for name, phone in [
            ("DEMO Customer A (synthetic)", "9800000001"),
            ("DEMO Customer B (synthetic)", "9800000002"),
            ("DEMO Customer C (synthetic)", "9800000003"),
        ]:
            customers.append(
                customer_service.create_customer(
                    session,
                    CustomerCreate(
                        full_name=name,
                        phone=phone,
                        address="Synthetic demo address",
                        city="Chennai",
                        state="Tamil Nadu",
                        pin_code="600001",
                        internal_notes="SYNTHETIC DEMO RECORD — not a real customer",
                    ),
                    admin.id,
                )
            )

        group = group_service.create_group(
            session,
            GroupCreate(
                name="DEMO Weekly Group (synthetic)",
                created_date=date(2026, 1, 1),
                notes="SYNTHETIC DEMO RECORD",
            ),
        )
        for customer in customers:
            group_service.add_member(session, group.id, customer.id)

        scheme = loan_scheme_service.create_scheme(
            session,
            LoanSchemeCreate(
                name="DEMO Flat 1%/week (synthetic)",
                description="SYNTHETIC DEMO — figures computed by the real Decimal engine",
                interest_method="flat",
                weekly_interest_rate=Decimal("1.0"),
                duration_weeks=10,
                allocation_policy="oldest_first",
            ),
        )
        loans = [
            loan_service.create_loan(
                session,
                LoanCreate(
                    customer_id=customer.id,
                    scheme_id=scheme.id,
                    group_id=group.id,
                    principal_amount=Decimal("10000.00"),
                    disbursement_date=date(2026, 11, 2),
                    notes="SYNTHETIC DEMO LOAN — totals computed by interest engine",
                ),
            )
            for customer in customers
        ]

        collection_service.record_payment(
            session,
            loans[0].id,
            CollectionCreate(
                amount=Decimal("2200.00"),
                payment_date=date(2026, 12, 7),
                notes="SYNTHETIC DEMO collection",
            ),
        )
        collection_service.record_payment(
            session,
            loans[1].id,
            CollectionCreate(
                amount=Decimal("1100.00"),
                payment_date=date(2026, 12, 14),
                notes="SYNTHETIC DEMO late collection",
            ),
        )
        collection_service.refresh_overdue(session, as_of=date(2026, 12, 16))

    print("SYNTHETIC demo data seeded (3 customers, 1 group, 1 scheme, 3 loans, 2 collections)")
    print("Demo login username: demo")
    print("Demo login password:", password)
    print("All financial figures come from the real Decimal engines; no KYC scores are invented.")


if __name__ == "__main__":
    main()
