"""迁移脚本与 models.py 保持一致；老库（create_all 建的、没有 alembic_version）可以平滑升级。"""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db import Base, engine
from app.migrate import upgrade_to_head

from .conftest import reset_schema


def test_models_match_migrations():
    reset_schema()
    upgrade_to_head()
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert diff == [], f"models.py 有改动但没有对应的迁移，请运行 alembic revision --autogenerate：{diff}"


def test_legacy_create_all_database_upgrades():
    """模拟 v0.2 用 create_all 建的库：只有部分表、没有 alembic_version，且已有数据。"""
    reset_schema()
    legacy = [t for name, t in Base.metadata.tables.items()
              if name not in ("device_usage_reports", "idle_reports", "system_settings")]
    Base.metadata.create_all(engine, tables=legacy)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO employees (name, role, active) VALUES ('老员工', 'admin', true)"))

    upgrade_to_head()

    insp = inspect(engine)
    assert insp.has_table("idle_reports") and insp.has_table("alembic_version")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM employees")).scalar() == "老员工"
    upgrade_to_head()  # 再次执行应无副作用
