"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes_simulations import router as sim_router
from app.api.routes_runs import router as runs_router
from app.api.routes_replay import router as replay_router
from app.api.routes_metrics import router as metrics_router
from app.api.routes_analysis import router as analysis_router
from app.api.routes_experiments import router as experiments_router

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Adaptive Execution Agent on a Limit Order Book Simulator",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sim_router)
app.include_router(runs_router)
app.include_router(replay_router)
app.include_router(metrics_router)
app.include_router(analysis_router)
app.include_router(experiments_router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.app_version}
