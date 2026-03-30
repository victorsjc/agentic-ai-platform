# app/api/main.py
"""FastAPI Application Entrypoint — wires DI, OTel, and Routers."""
from __future__ import annotations

import contextlib
from typing import AsyncIterator

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from app.api.routers import control, support, v1
from app.core.config import get_settings
from app.di.container import Container
from app.observability.otel import setup_otel


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Handles startup and shutdown events."""
    # 1. Setup DI Container
    container = Container()
    container.wire(modules=[v1, control, support])
    app.state.container = container
    
    # 2. Setup OTel
    settings = get_settings()
    setup_otel(
        service_name=settings.otel_service_name,
        endpoint=settings.otel_exporter_otlp_endpoint,
    )
    
    yield
    
    # 3. Shutdown
    await container.mcp_client().disconnect_all()


def create_app() -> FastAPI:
    """App factory."""
    settings = get_settings()
    
    app = FastAPI(
        title="Agentic AI Platform",
        version=settings.app_version,
        lifespan=lifespan,
    )
    
    # Instrumentation
    FastAPIInstrumentor.instrument_app(app)
    
    # Routes
    app.include_router(v1.router)
    app.include_router(control.router)
    app.include_router(support.router)
    
    @app.get("/health")
    async def health():
        return {"status": "ok", "version": settings.app_version}
        
    return app


app = create_app()
