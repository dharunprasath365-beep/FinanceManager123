"""Customer registration, search and lifecycle management."""

from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.customer import Customer
from app.models.customer_photo import CustomerPhoto
from app.models.identity_document import IdentityDocument
from app.models.kyc import KycVerification
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services import dashboard_service
from app.utils.id_generator import new_uuid, next_business_id
from app.utils.validators import normalize_phone, validate_pin_code


def _get(session: Session, customer_id: str) -> Customer:
    customer = session.scalar(select(Customer).where(Customer.id == customer_id))
    if customer is None:
        raise ApiError(404, "customer_not_found", "Customer not found")
    return customer


def create_customer(session: Session, payload: CustomerCreate, admin_id: str) -> Customer:
    phone = normalize_phone(payload.phone)
    alt_phone = normalize_phone(payload.alt_phone) if payload.alt_phone else None
    pin_code = validate_pin_code(payload.pin_code)
    now = datetime.now(UTC)

    customer = Customer(
        id=new_uuid(),
        customer_id=next_business_id(session, "customer", "CUS"),
        full_name=payload.full_name,
        phone=phone,
        alt_phone=alt_phone,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        pin_code=pin_code,
        preferred_language=payload.preferred_language,
        status="active",
        internal_notes=payload.internal_notes,
        registered_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(customer)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(
            409, "duplicate_customer", "A customer with this phone number already exists"
        ) from exc
    return customer


def list_customers(
    session: Session,
    *,
    search: str | None,
    status: str | None,
    skip: int,
    limit: int,
) -> tuple[list[Customer], int]:
    statement = select(Customer)
    count_statement = select(func.count()).select_from(Customer)
    if search:
        pattern = f"%{search.strip()}%"
        condition = or_(
            Customer.customer_id.ilike(pattern),
            Customer.full_name.ilike(pattern),
            Customer.phone.ilike(pattern),
        )
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)
    if status:
        statement = statement.where(Customer.status == status)
        count_statement = count_statement.where(Customer.status == status)

    total = int(session.scalar(count_statement) or 0)
    rows = session.scalars(
        statement.order_by(Customer.created_at.desc()).offset(skip).limit(limit)
    ).all()
    return list(rows), total


def get_customer(session: Session, customer_id: str) -> Customer:
    return _get(session, customer_id)


def update_customer(
    session: Session, customer_id: str, payload: CustomerUpdate, admin_id: str
) -> Customer:
    customer = _get(session, customer_id)
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"] is not None:
        data["phone"] = normalize_phone(data["phone"])
    if "alt_phone" in data and data["alt_phone"] is not None:
        data["alt_phone"] = normalize_phone(data["alt_phone"])
    if "pin_code" in data and data["pin_code"] is not None:
        data["pin_code"] = validate_pin_code(data["pin_code"])
    for field, value in data.items():
        setattr(customer, field, value)
    customer.updated_at = datetime.now(UTC)
    session.add(customer)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(
            409, "duplicate_customer", "Another customer already uses this phone number"
        ) from exc
    return customer


def archive_customer(
    session: Session, customer_id: str, admin_id: str, reason: str | None
) -> Customer:
    customer = _get(session, customer_id)
    customer.status = "archived"
    customer.archived_at = datetime.now(UTC)
    customer.updated_at = customer.archived_at
    session.add(customer)
    session.commit()
    return customer


def customer_summary(session: Session, customer_id: str) -> dict:
    customer = _get(session, customer_id)
    latest = session.scalar(
        select(KycVerification)
        .where(KycVerification.customer_id == customer.id)
        .order_by(KycVerification.created_at.desc())
    )
    documents = session.scalar(
        select(func.count())
        .select_from(IdentityDocument)
        .where(
            IdentityDocument.customer_id == customer.id,
            IdentityDocument.is_active.is_(True),
        )
    )
    photos = session.scalar(
        select(func.count())
        .select_from(CustomerPhoto)
        .where(
            CustomerPhoto.customer_id == customer.id,
            CustomerPhoto.is_active.is_(True),
        )
    )
    return {
        "customer_id": customer.customer_id,
        "kyc_status": latest.status if latest else "not_started",
        "document_count": int(documents or 0),
        "photo_count": int(photos or 0),
        **dashboard_service.customer_loan_totals(session, customer.id),
    }
