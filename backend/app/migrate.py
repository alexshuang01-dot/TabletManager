"""启动时自动执行数据库迁移（alembic upgrade head）。"""

from pathlib import Path

from alembic import command
from alembic.config import Config

from .db import engine

BACKEND_DIR = Path(__file__).resolve().parent.parent


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.attributes["configure_logger"] = False  # 不覆盖 uvicorn 的日志配置
    return cfg


def upgrade_to_head(revision: str = "head") -> None:
    cfg = alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, revision)
