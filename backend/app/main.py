from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import Base, SessionLocal, engine
from .routers import applications, auth, devices, employees, idle, loans, my, stats
from .seed import seed_if_empty
from .services.transfer import TransitionError


@asynccontextmanager
async def lifespan(_: FastAPI):
    # v0 直接建表；表结构稳定后切换到 Alembic 迁移
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


app = FastAPI(title="Tablet Manager", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(TransitionError)
async def transition_error_handler(_: Request, exc: TransitionError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.get("/api/health")
def health():
    return {"ok": True}


for r in (auth, employees, devices, applications, loans, idle, my, stats):
    app.include_router(r.router)
