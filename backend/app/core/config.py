from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://rupeedial:rupeedial@localhost:5432/rupeedial_crm"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    mobile_access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30
    public_lead_api_key: str = "change-me"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://localhost:8081,http://127.0.0.1:8081,http://localhost:19006,https://rupeedial.com,https://www.rupeedial.com"
    admin_email: str = "admin@rupeedial.com"
    admin_password: str = "Admin@12345"
    admin_name: str = "RupeeDial Admin"
    crm_public_url: str = "https://crm.rupeedial.com"
    smtp_host: str = "smtp.hostinger.com"
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_from_name: str = "RupeeDial"
    password_reset_minutes: int = 30
    document_storage_dir: str = ""
    document_s3_bucket: str = ""
    document_s3_access_key: str = ""
    document_s3_secret_key: str = ""
    document_s3_region: str = "ap-south-1"
    document_s3_endpoint: str = ""
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    telephony_click_url: str = ""
    telephony_api_key: str = ""
    telephony_virtual_number: str = ""
    redis_url: str = ""
    app_env: str = "local"
    mobile_otp_mock: bool = True
    rudra_sync_tasks: bool = False
    rudra_local_ai: bool = False
    ollama_base_url: str = ""
    rudra_local_model: str = "qwen2.5:0.5b"
    meta_live_enabled: bool = False
    meta_verify_token: str = ""
    meta_app_secret: str = ""
    meta_page_access_token: str = ""
    meta_graph_version: str = "v21.0"

    @property
    def meta_credentials_ready(self) -> bool:
        return bool(self.meta_verify_token.strip() and self.meta_app_secret.strip() and self.meta_page_access_token.strip())

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)

    @property
    def razorpay_enabled(self) -> bool:
        return bool(self.razorpay_key_id and self.razorpay_key_secret)

    @property
    def document_s3_ready(self) -> bool:
        return bool(self.document_s3_bucket.strip() and self.document_s3_access_key.strip() and self.document_s3_secret_key.strip())

    @property
    def telephony_ready(self) -> bool:
        return bool(self.telephony_click_url.strip() and self.telephony_api_key.strip() and self.telephony_virtual_number.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def redis_ready(self) -> bool:
        return bool(self.redis_url.strip())


settings = Settings()
