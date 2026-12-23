from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_PRODUCTION_SECRET_LENGTH = 32
MIN_PRODUCTION_SECRET_UNIQUE_CHARS = 12
SECRET_PLACEHOLDERS = ("change-me", "changeme", "your-secret", "secret-key", "example", "placeholder")


class ConfigurationError(ValueError):
    """The settings are unsafe for the configured environment."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CareerLens API"
    environment: str = "development"
    database_url: str
    secret_key: str
    cors_origins: list[str] = ["http://localhost:5173"]
    enable_docs: bool | None = None

    # Behind a reverse proxy (Render, Vercel...) the client address is in X-Forwarded-For.
    # Only enable when a trusted proxy sets that header, otherwise clients can spoof it.
    trust_proxy_headers: bool = False

    upload_dir: str = "uploads"
    max_upload_size_bytes: int = 5 * 1024 * 1024  # 5 MB
    max_request_bytes: int = 6 * 1024 * 1024
    max_pdf_pages: int = 20

    login_attempts_per_ip: int = 10  # per 5 minutes
    login_failures_per_email_and_ip: int = 5  # per 15 minutes
    login_failures_per_email: int = 20  # per hour, across all addresses
    register_per_ip_per_hour: int = 5
    upload_per_user_per_hour: int = 20
    analysis_per_user_per_hour: int = 30

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_max_output_tokens: int = 2048
    llm_max_resume_chars: int = 8000
    llm_max_job_chars: int = 4000

    llm_chat_max_output_tokens: int = 700
    chat_max_message_chars: int = 1000
    chat_history_messages: int = 10
    chat_max_messages_per_hour: int = 30

    llm_optimize_max_output_tokens: int = 4096
    optimize_max_per_hour: int = 10

    max_applications_per_user: int = 500

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def docs_enabled(self) -> bool:
        return self.enable_docs if self.enable_docs is not None else not self.is_production

    @model_validator(mode="after")
    def _refuse_unsafe_configuration(self) -> "Settings":
        if not self.secret_key.strip():
            raise ConfigurationError("SECRET_KEY must not be empty")
        if not self.is_production:
            return self

        problems = []
        key = self.secret_key
        if len(key) < MIN_PRODUCTION_SECRET_LENGTH:
            problems.append(f"SECRET_KEY must be at least {MIN_PRODUCTION_SECRET_LENGTH} characters")
        if len(set(key)) < MIN_PRODUCTION_SECRET_UNIQUE_CHARS:
            problems.append("SECRET_KEY looks low-entropy; generate one with `python -c \"import secrets; print(secrets.token_urlsafe(48))\"`")
        if any(marker in key.lower() for marker in SECRET_PLACEHOLDERS):
            problems.append("SECRET_KEY is still a placeholder value")
        if any(origin.strip() == "*" for origin in self.cors_origins):
            problems.append("CORS_ORIGINS must list explicit origins, not '*'")
        insecure = [o for o in self.cors_origins if not o.startswith("https://")]
        if insecure:
            problems.append(f"CORS_ORIGINS must use https in production (found {', '.join(insecure)})")
        if problems:
            raise ConfigurationError("Unsafe production configuration: " + "; ".join(problems))
        return self


settings = Settings()
