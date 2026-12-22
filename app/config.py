from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "OptiPlan API"
    app_env: str = "development"
    db_host: str = "db"
    db_port: int = 5432
    db_user: str = "optiplan"
    db_password: str = "optiplan_secret"
    db_name: str = "optiplan_db"

    # Настройки сессий
    session_cookie_name: str = "optiplan_session"
    session_expire_hours: int = 24
    cookie_secure: bool = False  # False для локального запуска по HTTP в Docker

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
