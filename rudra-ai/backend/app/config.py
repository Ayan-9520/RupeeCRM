from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "RUDRA AI"
    database_url: str = "sqlite:///./data/rudra.db"
    jwt_secret: str = "change-me-rudra-secret"
    admin_email: str = "admin@rudra.local"
    admin_password: str = "Rudra@12345"
    cors_origins: str = "http://localhost:8090,http://127.0.0.1:8090,http://localhost:8080,http://127.0.0.1:8080,https://crm.rupeedial.com"
    meta_live_enabled: bool = False
    meta_verify_token: str = ""
    meta_app_secret: str = ""
    meta_page_access_token: str = ""
    meta_graph_version: str = "v21.0"
    meta_test_ingest: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def meta_credentials_ready(self) -> bool:
        return bool(self.meta_verify_token.strip() and self.meta_app_secret.strip() and self.meta_page_access_token.strip())

    @property
    def meta_live(self) -> bool:
        return bool(self.meta_live_enabled and self.meta_credentials_ready)


settings = Settings()
