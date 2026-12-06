from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

EMBEDDING_DIM = 384


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "Szczecin Events"
    database_url: str = "postgresql+psycopg://szczecin:szczecin@localhost:5432/szczecin_events"
    jwt_secret: str = "change-me"
    cors_origins: str = "http://localhost:5173"
    city: str = "Szczecin"
    scraper_user_agent: str = "SzczecinEventsBot/0.1 (student thesis project, ZUT Szczecin)"
    scrape_interval_hours: int = 6
    # sent to Nominatim with every lookup, as its usage policy asks
    contact_email: str = ""

    # Optional OpenAI-compatible chat API for the assistant (OpenAI, Gemini, Ollama, …).
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = "gpt-4o-mini"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
