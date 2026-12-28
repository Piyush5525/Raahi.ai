"""Settings of V1, from backend/.env, then .env in the main folder, then the environment (which wins). Keys are never printed.

    python backend/src/v1/settings.py     # makes the missing local passwords in backend/.env; prints only names
"""
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[2]
ENV_FILES = (BACKEND.parent / ".env", BACKEND / ".env")
OUTSIDE = ("google_maps", "google", "mapbox", "mappls", "cesium", "tomtom", "here")  # each may send a bill
OFF = "switched off: RAAHI runs in zero-cost mode (other/docs/ZERO_COST_AUDIT.md)"
NOT_CHOSEN = "switched off: not named in RAAHI_APPROVED_PROVIDERS"


def named(*names):
    return Field(None, validation_alias=AliasChoices(*names))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILES, env_file_encoding="utf-8-sig", extra="ignore", env_ignore_empty=True)

    # Nothing that could cost money is asked unless the owner turned this off AND named the provider, both by hand in .env
    zero_cost: bool = Field(True, validation_alias=AliasChoices("RAAHI_ZERO_COST"))
    approved_providers: str = Field("", validation_alias=AliasChoices("RAAHI_APPROVED_PROVIDERS"))  # for example: mapbox,cesium

    google_key: SecretStr | None = named("GOOGLE_MAPS_API_KEY", "Google_Routes_API")
    # made for browsers and limited to our addresses at Google; never the key of Google Routes above
    google_browser_key: SecretStr | None = named("VITE_GOOGLE_MAPS_API_KEY", "GOOGLE_MAPS_BROWSER_KEY")
    google_map_id: str = "DEMO_MAP_ID"  # Google's own id for trying markers out; make one of your own in the Google console
    mapbox_token: SecretStr | None = named("MAPBOX_ACCESS_TOKEN", "MAPBOX_API")  # a public token (pk.), asked from here so that its use is counted
    mappls_key: SecretStr | None = named("MAPPLS_API_KEY", "Mappls_MapmyIndia")  # stays on this server
    cesium_token: SecretStr | None = named("CESIUM_ION_ACCESS_TOKEN", "cesium_ion")
    here_key: SecretStr | None = named("HERE_API_KEY")  # optional, no provider is written for it
    tomtom_key: SecretStr | None = named("TOMTOM_API_KEY")
    # TomTom's terms need a written agreement for our use (other/docs/tomtom_terms.md). Until the owner sets this, its data is not shown.
    tomtom_display_approved: bool = False
    tomtom_polling: bool = False

    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    postgres_db: str = "raahi"
    postgres_user: str = "raahi"
    postgres_password: SecretStr | None = None
    postgres_port: int = 5432
    redis_password: SecretStr | None = None
    redis_port: int = 6379
    osrm_base_url: str = "http://127.0.0.1:5000"
    app_env: str = "development"
    log_level: str = "INFO"

    def permits(self, provider):
        """May this outside provider be asked at all?"""
        return not self.zero_cost and provider in OUTSIDE and provider in {p.strip().lower() for p in self.approved_providers.split(",")}

    def database(self):
        """The address of the database, or None if it was never set up."""
        if self.database_url:
            return self.database_url.get_secret_value()
        if self.postgres_password:
            return (f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password.get_secret_value()}"
                    f"@127.0.0.1:{self.postgres_port}/{self.postgres_db}")

    def cache(self):
        if self.redis_url:
            return self.redis_url.get_secret_value()
        if self.redis_password:
            return f"redis://:{self.redis_password.get_secret_value()}@127.0.0.1:{self.redis_port}/0"


@lru_cache
def settings():
    return Settings()


def make_missing(path=BACKEND / ".env"):
    """Adds the local database and cache settings that are not there yet. Never changes a line that exists."""
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    have = {line.split("=", 1)[0].strip() for line in text.splitlines() if "=" in line and not line.lstrip().startswith("#")}
    wanted = {"POSTGRES_DB": "raahi", "POSTGRES_USER": "raahi", "POSTGRES_PASSWORD": secrets.token_urlsafe(24), "REDIS_PASSWORD": secrets.token_urlsafe(24)}
    new = [f"{k}={v}" for k, v in wanted.items() if k not in have]
    if new:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(("" if not text or text.endswith("\n") else "\n") + "\n".join(new) + "\n")
    return [line.split("=")[0] for line in new]


if __name__ == "__main__":
    print("added to backend/.env:", ", ".join(make_missing()) or "nothing, all there")
