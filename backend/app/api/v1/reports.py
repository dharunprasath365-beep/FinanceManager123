"""Dashboard + reports + PDF/XLSX export endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.services import dashboard_service, export_service, report_service

router = APIRouter(tags=["reports"])


@router.get("/dashboard")
def dashboard(
    as_of: date = Query(default_factory=date.today),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    return dashboard_service.dashboard(db, as_of=as_of)


def _render(
    fmt: str, *, sheet: str, title: str, headers: list[str], rows: list[list], filename: str
):
    if fmt == "excel":
        data = export_service.to_xlsx(sheet_name=sheet, headers=headers, rows=rows, title=title)
        return Response(
            content=data,
            media_type=export_service.XLSX_MEDIA,
            headers={"Content-Disposition": f'attachment; filename="{filename}.xlsx"'},
        )
    if fmt == "pdf":
        data = export_service.to_pdf(title=title, headers=headers, rows=rows)
        return Response(
            content=data,
            media_type=export_service.PDF_MEDIA,
            headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
        )
    return None


@router.get("/reports/loan-portfolio")
def loan_portfolio(
    format: str = Query(default="json", pattern="^(json|pdf|excel)$"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    headers, rows = report_service.loan_portfolio(db)
    rendered = _render(
        format,
        sheet="Loan portfolio",
        title="Loan portfolio",
        headers=headers,
        rows=rows,
        filename="loan-portfolio",
    )
    if rendered is not None:
        return rendered
    return {"headers": headers, "rows": rows, "total": len(rows)}


@router.get("/reports/collections")
def collections_report(
    start: date,
    end: date,
    format: str = Query(default="json", pattern="^(json|pdf|excel)$"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    headers, rows = report_service.collections_report(db, start=start, end=end)
    rendered = _render(
        format,
        sheet="Collections",
        title=f"Collections {start} to {end}",
        headers=headers,
        rows=rows,
        filename="collections",
    )
    if rendered is not None:
        return rendered
    return {
        "headers": headers,
        "rows": rows,
        "total": len(rows),
        "start": start.isoformat(),
        "end": end.isoformat(),
    }


@router.get("/reports/overdue")
def overdue_report(
    as_of: date = Query(default_factory=date.today),
    format: str = Query(default="json", pattern="^(json|pdf|excel)$"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    headers, rows = report_service.overdue_report(db, as_of=as_of)
    rendered = _render(
        format,
        sheet="Overdue",
        title=f"Overdue as of {as_of}",
        headers=headers,
        rows=rows,
        filename="overdue",
    )
    if rendered is not None:
        return rendered
    return {"headers": headers, "rows": rows, "total": len(rows), "as_of": as_of.isoformat()}


@router.get("/reports/customers/{customer_id}/loans")
def customer_loans_report(
    customer_id: str,
    format: str = Query(default="json", pattern="^(json|pdf|excel)$"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    headers, rows = report_service.customer_loans_report(db, customer_id)
    rendered = _render(
        format,
        sheet="Customer loans",
        title=f"Customer {customer_id} loans",
        headers=headers,
        rows=rows,
        filename=f"customer-{customer_id}-loans",
    )
    if rendered is not None:
        return rendered
    return {"headers": headers, "rows": rows, "total": len(rows)}
