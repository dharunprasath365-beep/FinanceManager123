"""Collection + ledger endpoints."""

from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.models.transaction import TXN_ADVANCE, Transaction
from app.schemas.transaction import (
    AdjustmentCreate,
    AdvanceCreate,
    ApplyAdvance,
    CollectionCreate,
    LedgerOut,
    ReversalCreate,
    TransactionOut,
)
from app.services import audit_service, collection_service, interest_engine, loan_service
from app.services.interest_engine import money_str
from app.utils.id_generator import new_uuid, next_business_id

router = APIRouter(tags=["collections"])


def _out(txn: Transaction) -> TransactionOut:
    return TransactionOut.model_validate(txn)


@router.post("/loans/{loan_id}/collections", response_model=TransactionOut, status_code=201)
def record_collection(
    loan_id: str,
    payload: CollectionCreate,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TransactionOut:
    txn = collection_service.record_payment(db, loan_id, payload, admin_id=admin.id)
    audit_service.record(
        db,
        "collection.recorded",
        admin_id=admin.id,
        entity_type="transaction",
        entity_id=txn.id,
        details={"loan_id": loan_id, "amount": money_str(txn.amount), "type": txn.type},
        created_at=datetime.now(UTC),
    )
    db.commit()
    db.refresh(txn)
    return _out(txn)


@router.post("/loans/{loan_id}/advance", response_model=TransactionOut, status_code=201)
def record_advance(
    loan_id: str,
    payload: AdvanceCreate,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TransactionOut:
    loan = loan_service.get_loan(db, loan_id)
    now = datetime.now(UTC)
    txn = Transaction(
        id=new_uuid(),
        transaction_id=next_business_id(db, "transaction", "TXN", 6),
        customer_id=loan.customer_id,
        loan_id=loan.id,
        group_id=loan.group_id,
        type=TXN_ADVANCE,
        amount=interest_engine.round_money(payload.amount),
        payment_date=payload.payment_date,
        reference=payload.reference,
        notes=payload.notes,
        created_by=admin.id,
        created_at=now,
    )
    db.add(txn)
    loan.advance_balance = interest_engine.round_money(loan.advance_balance + payload.amount)
    db.add(loan)
    audit_service.record(
        db,
        "advance.recorded",
        admin_id=admin.id,
        entity_type="transaction",
        entity_id=txn.id,
        details={"loan_id": loan_id, "amount": money_str(txn.amount)},
        created_at=now,
    )
    db.commit()
    db.refresh(txn)
    return _out(txn)


@router.post("/loans/{loan_id}/apply-advance", response_model=TransactionOut)
def apply_advance(
    loan_id: str,
    payload: ApplyAdvance,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TransactionOut:
    collection_service.apply_advance(db, loan_id, payload.payment_date, admin_id=admin.id)
    # return the latest advance_applied transaction
    rows = collection_service.ledger(db, loan_id=loan_id, limit=1)
    txn = rows[0] if rows else None
    if txn is None:
        raise RuntimeError("advance application did not record a transaction")
    return _out(txn)


@router.post("/loans/{loan_id}/adjustment", response_model=TransactionOut, status_code=201)
def record_adjustment(
    loan_id: str,
    payload: AdjustmentCreate,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TransactionOut:
    txn = collection_service.adjustment(
        db,
        loan_id,
        items=payload.items,
        effective_date=payload.effective_date,
        notes=payload.notes,
        admin_id=admin.id,
    )
    audit_service.record(
        db,
        "adjustment.recorded",
        admin_id=admin.id,
        entity_type="transaction",
        entity_id=txn.id,
        details={"loan_id": loan_id, "amount": money_str(txn.amount)},
        created_at=datetime.now(UTC),
    )
    db.commit()
    return _out(txn)


@router.post(
    "/transactions/{transaction_id}/reverse", response_model=TransactionOut, status_code=201
)
def reverse_transaction(
    transaction_id: str,
    payload: ReversalCreate,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TransactionOut:
    txn = collection_service.reversal(
        db,
        transaction_id,
        effective_date=payload.effective_date,
        notes=payload.notes,
        admin_id=admin.id,
    )
    audit_service.record(
        db,
        "transaction.reversed",
        admin_id=admin.id,
        entity_type="transaction",
        entity_id=txn.id,
        details={"reversed": transaction_id, "amount": money_str(txn.amount)},
        created_at=datetime.now(UTC),
    )
    db.commit()
    return _out(txn)


@router.post("/admin/refresh-overdue")
def refresh_overdue(
    as_of: date = Query(...),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    count = collection_service.refresh_overdue(db, as_of=as_of)
    audit_service.record(
        db,
        "overdue.refreshed",
        admin_id=admin.id,
        entity_type="loan_installment",
        details={"as_of": as_of.isoformat(), "count": count},
        created_at=datetime.now(UTC),
    )
    db.commit()
    return {"as_of": as_of.isoformat(), "updated": count}


@router.get("/loans/{loan_id}/ledger", response_model=LedgerOut)
def loan_ledger(
    loan_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LedgerOut:
    loan = loan_service.get_loan(db, loan_id)
    rows = collection_service.ledger(db, loan_id=loan_id)
    return LedgerOut(
        customer_id=loan.customer_id,
        loan_id=loan.id,
        items=[_out(t) for t in rows],
        total=len(rows),
        total_collected=money_str(collection_service.total_collected(db, loan_id=loan_id)),
        advance_balance=money_str(loan.advance_balance),
        amount_paid=money_str(loan.amount_paid),
        outstanding_amount=money_str(loan.outstanding_amount),
    )


@router.get("/customers/{customer_id}/ledger", response_model=LedgerOut)
def customer_ledger(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LedgerOut:
    rows = collection_service.ledger(db, customer_id=customer_id)
    return LedgerOut(
        customer_id=customer_id,
        loan_id=None,
        items=[_out(t) for t in rows],
        total=len(rows),
        total_collected=money_str(collection_service.total_collected(db, customer_id=customer_id)),
    )


@router.get("/loans/{loan_id}/overdue", response_model=list[dict])
def overdue(
    loan_id: str,
    as_of: date = Query(...),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = collection_service.overdue_installments(db, loan_id=loan_id, as_of=as_of)
    return [
        {
            "installment_number": i.installment_number,
            "due_date": i.due_date.isoformat(),
            "outstanding_amount": money_str(i.outstanding_amount),
        }
        for i in rows
    ]
