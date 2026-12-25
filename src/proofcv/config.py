import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr


class Settings(BaseModel):
    data_dir: Path = Path(".private")
    provider: Literal["demo", "openai"] = "demo"
    model: str = ""
    openai_key: SecretStr | None = None
    openai_base_url: str = ""
    github_token: SecretStr | None = None
    soffice: str = ""
    per_requirement: int = Field(4, ge=1, le=4)
    per_job: int = Field(60, ge=1, le=60)
    wall_seconds: int = Field(120, ge=1, le=600)
    request_seconds: int = Field(20, ge=20, le=60)
    max_output_tokens: int = Field(2400, ge=256, le=4000)
    investigation_calls: int = Field(12, ge=1, le=24)
    model_calls: int = Field(24, ge=1, le=48)
    configuration_error: str = ""

    @property
    def is_openrouter(self) -> bool:
        try:
            return urlsplit(self.openai_base_url).hostname == "openrouter.ai"
        except ValueError:
            return False

    @property
    def provider_error(self) -> str:
        if self.configuration_error:
            return self.configuration_error
        if self.provider == "openai" and not (self.model and self.openai_key):
            return "Set PROOFCV_MODEL and OPENAI_API_KEY in .env to enable live investigation."
        if self.provider == "openai" and self.openai_base_url:
            try:
                endpoint = urlsplit(self.openai_base_url)
                if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname
                        or endpoint.username is not None or endpoint.password is not None
                        or endpoint.query or endpoint.fragment
                        or (endpoint.scheme == "http" and endpoint.hostname not in {"localhost", "127.0.0.1", "::1"})
                        or endpoint.port == 0 or any(character.isspace() for character in self.openai_base_url)):
                    raise ValueError
            except ValueError:
                return "Use an HTTPS provider API base URL or a loopback HTTP endpoint in .env."
        return ""


def load_settings() -> Settings:
    env = {**dotenv_values(interpolate=False), **os.environ}
    provider = env.get("PROOFCV_PROVIDER", "demo")
    valid_provider = provider in {"demo", "openai"}
    return Settings(
        data_dir=env.get("PROOFCV_DATA_DIR", ".private"),
        provider=provider if valid_provider else "openai",
        configuration_error="" if valid_provider else "Set PROOFCV_PROVIDER to openai or demo in .env.",
        model=env.get("PROOFCV_MODEL", ""),
        openai_key=env.get("OPENAI_API_KEY") or None,
        openai_base_url=env.get("PROOFCV_OPENAI_BASE_URL", ""),
        github_token=env.get("PROOFCV_GITHUB_TOKEN") or None,
        soffice=env.get("PROOFCV_SOFFICE", ""),
        request_seconds=env.get("PROOFCV_REQUEST_SECONDS", "20"),
    )
