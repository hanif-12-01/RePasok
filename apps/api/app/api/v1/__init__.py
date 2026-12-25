"""Pendaftaran seluruh router `/api/v1`."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import agent, analyses, auth, health, orders, proposals, slots, stocks, stores

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router, tags=["health"])
api_v1_router.include_router(auth.router, tags=["auth"])
api_v1_router.include_router(stocks.router, tags=["stocks"])
api_v1_router.include_router(slots.router, tags=["slots"])
api_v1_router.include_router(stores.router, tags=["stores"])
api_v1_router.include_router(orders.router, tags=["orders"])
api_v1_router.include_router(analyses.router, tags=["analyses"])
api_v1_router.include_router(agent.router, tags=["agent"])
api_v1_router.include_router(proposals.router, tags=["proposals"])
