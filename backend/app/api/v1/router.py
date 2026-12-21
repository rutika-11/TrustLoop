"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analyses,
    auth,
    fraud,
    health,
    intelligence,
    loans,
    network,
    notifications,
    reports,
    users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(fraud.router)
api_v1_router.include_router(loans.router)
api_v1_router.include_router(analyses.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(network.router)
api_v1_router.include_router(intelligence.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(admin.router)
