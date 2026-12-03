"""Aggregates all v1 API routers. New modules are registered here."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    collections,
    customers,
    documents,
    groups,
    health,
    kyc,
    loan_schemes,
    loans,
    photos,
    reports,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(customers.router)
api_router.include_router(documents.router)
api_router.include_router(photos.router)
api_router.include_router(kyc.router)
api_router.include_router(groups.router)
api_router.include_router(loan_schemes.router)
api_router.include_router(loans.router)
api_router.include_router(collections.router)
api_router.include_router(reports.router)
