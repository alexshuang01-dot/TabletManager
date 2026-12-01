import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://tablet:tablet@localhost:5432/tablet_test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:  # lifespan 会建表并写入种子数据
        yield c


def login(client: TestClient, name: str) -> dict:
    users = client.get("/api/auth/dev-users").json()
    emp = next(u for u in users if u["name"] == name)
    token = client.post("/api/auth/dev-login", json={"employee_id": emp["id"]}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
