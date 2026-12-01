from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://tablet:tablet@localhost:5432/tablet"
    jwt_secret: str = "dev-secret-change-me"
    jwt_expire_hours: int = 24 * 7
    # 开发登录：选择员工直接登录。接入钉钉免登后应关闭。
    enable_dev_login: bool = True
    device_code_prefix: str = "TB"
    # 计算闲置天数时使用的时区
    timezone: str = "Asia/Shanghai"
    # 设备照片存放目录（Docker 中挂载为数据卷）
    upload_dir: str = "./data/uploads"
    max_photo_mb: int = 5


settings = Settings()
