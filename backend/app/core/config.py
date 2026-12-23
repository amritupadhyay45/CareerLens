from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CareerLens API"
    environment: str = "development"
    database_url: str
    secret_key: str
    cors_origins: list[str] = ["http://localhost:5173"]

    upload_dir: str = "uploads"
    max_upload_size_bytes: int = 5 * 1024 * 1024  # 5 MB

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


settings = Settings()
