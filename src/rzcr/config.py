"""Réglages, lus dans `.env`. Aucun secret n'a de valeur par défaut."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    postgres_password: str
    db_host: str = "127.0.0.1"
    db_port: int = 5434
    db_name: str = "control_room"
    agent_ro_password: str
    saboteur_password: str
    corrector_password: str
    web_ro_password: str
    engine_password: str

    api_key: str
    mask_secret: str  # sert à anonymiser les noms à l'import

    # N'importe quel modèle connu de LiteLLM : ollama_chat/…, gemini/…, anthropic/…, openai/…
    investigator_model: str = ""
    contradictor_model: str = ""
    reader_model: str = ""  # lit les messages des visiteurs. Vide : le modèle de l'enquêteur
    llm_rpm: int = 60
    llm_concurrency: int = 4
    llm_timeout: int = 180  # secondes : un modèle local met du temps à se charger
    llm_reasoning: str = ""  # none, low, medium, high. Vide : le choix du modèle
    llm_max_tokens: int = 2000  # par réponse : un petit modèle peut se mettre à radoter
    max_tool_steps: int = 8
    max_case_usd: float = 0.10

    kafka_url: str = "127.0.0.1:9095"
    kafka_topic: str = "rz.changes"

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = "http://127.0.0.1:3000"

    def dsn(self, role: str = "owner") -> str:
        password = self.postgres_password if role == "owner" else getattr(self, f"{role}_password")
        return f"postgresql://{role}:{password}@{self.db_host}:{self.db_port}/{self.db_name}"


@lru_cache
def settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
