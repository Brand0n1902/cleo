import os
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict

# The repo's single .env, seen from apps/api (where every command runs). In Docker it does not
# exist and the values come from docker-compose.yml.
ENV_FILE = "../../.env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    vault_key: str
    # Signs the platform session cookie. Development value in .env.example only.
    session_secret: str
    # True behind https; false in development, where the platform runs over http.
    session_cookie_secure: bool = False
    # Password of the demo users created by the seed (development only).
    demo_users_password: str = "cleo-demo-2026"
    # Only the seed reads it: at runtime companies come from the database.
    tenant_config_path: Path = Path("../../tenants/cobranzas-demo.yaml")
    # Demo company API: only the seed reads it, to create Cobranzas Demo's tenant_apis.
    cobranzas_demo_api_url: str = "http://localhost:8100"
    cobranzas_demo_api_key: str = ""
    # Lets uploaded company APIs use http and local hosts (development and Compose only).
    company_api_allow_http: bool = False

    # Origins allowed to call the public chat API (/api/chat), comma-separated.
    chat_allowed_origins: str = "http://localhost:8090"

    @property
    def chat_origins(self) -> list[str]:
        return [origin.strip() for origin in self.chat_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def identity_secret(tenant_slug: str) -> str | None:
    """Key that verifies a company's identity tokens: IDENTITY_SECRET__<SLUG_WITH_UNDERSCORES>.

    One variable per company, so it is read by name from the environment or from .env.
    """
    name = "IDENTITY_SECRET__" + tenant_slug.upper().replace("-", "_")
    return os.environ.get(name) or _dotenv().get(name) or None


@lru_cache
def _dotenv() -> dict[str, str | None]:
    return dotenv_values(ENV_FILE)
