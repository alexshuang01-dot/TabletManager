import os
import tempfile

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://tablet:tablet@localhost:5432/tablet_test")
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp(prefix="tm-uploads-"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sqlalchemy import text  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402


def reset_schema() -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))


@pytest.fixture()
def client():
    reset_schema()
    with TestClient(app) as c:  # lifespan 会执行迁移并写入种子数据
        yield c


def login(client: TestClient, name: str) -> dict:
    users = client.get("/api/auth/dev-users").json()
    emp = next(u for u in users if u["name"] == name)
    token = client.post("/api/auth/dev-login", json={"employee_id": emp["id"]}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
