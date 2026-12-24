import os
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr, model_validator


class Settings(BaseModel):
    data_dir: Path = Path(".private")
    provider: Literal["demo", "openai"] = "demo"
    model: str = ""
    openai_key: SecretStr | None = None
    openai_base_url: str = ""
    github_token: SecretStr | None = None
    soffice: str = ""
    portfolio_hosts: frozenset[str] = frozenset()
    per_requirement: int = Field(4, ge=1, le=4)
    per_job: int = Field(60, ge=1, le=60)
    wall_seconds: int = Field(120, ge=1, le=600)
    max_output_tokens: int = Field(2400, ge=256, le=4000)

    @model_validator(mode="after")
    def provider_configured(self):
        if self.provider == "openai" and not (self.model and self.openai_key):
            raise ValueError("Set PROOFCV_MODEL and OPENAI_API_KEY for the OpenAI provider.")
        return self


def load_settings() -> Settings:
    env = {**dotenv_values(interpolate=False), **os.environ}
    return Settings(
        data_dir=env.get("PROOFCV_DATA_DIR", ".private"),
        provider=env.get("PROOFCV_PROVIDER", "demo"),
        model=env.get("PROOFCV_MODEL", ""),
        openai_key=env.get("OPENAI_API_KEY") or None,
        openai_base_url=env.get("PROOFCV_OPENAI_BASE_URL", ""),
        github_token=env.get("PROOFCV_GITHUB_TOKEN") or None,
        soffice=env.get("PROOFCV_SOFFICE", ""),
        portfolio_hosts=frozenset(
            host.strip().lower() for host in (env.get("PROOFCV_PORTFOLIO_HOSTS") or "").split(",")
            if host.strip()
        ),
    )
