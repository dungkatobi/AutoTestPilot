"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    ai_configs,
    api_specs,
    automation,
    exports,
    projects,
    reports,
    requirements,
    test_cases,
)

api_router = APIRouter()
api_router.include_router(projects.router)
api_router.include_router(ai_configs.router)
api_router.include_router(requirements.router)
api_router.include_router(test_cases.router)
api_router.include_router(exports.router)
api_router.include_router(reports.router)
api_router.include_router(api_specs.router)
api_router.include_router(automation.router)
