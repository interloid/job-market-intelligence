from fastapi import APIRouter

from app.api.v1.endpoints import auth_router, job_router

router = APIRouter()

router.include_router(job_router.router)
router.include_router(auth_router.router)
