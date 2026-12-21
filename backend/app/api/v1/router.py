"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1 import auth, fraud, health, intelligence, network, users

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(fraud.router)
api_v1_router.include_router(network.router)
api_v1_router.include_router(intelligence.router)
