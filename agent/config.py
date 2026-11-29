from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, SecretStr
import os


ROOT = Path(__file__).resolve().parents[1]
SANDBOX = "https://hackathon.girisimciler.co/api/v1"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)
    base_url: str = SANDBOX
    sandbox_key: SecretStr = SecretStr("")
    llm_key: SecretStr = SecretStr("")
    provider: str = "openai"
    model: str = "gpt-6-luna"
    version: str = "dev"
    dev_helper: bool = False

    @classmethod
    def load(cls, path: Path = ROOT / ".env"):
        env = {**dotenv_values(path), **os.environ}
        if env.get("SANDBOX_API_BASE_URL", SANDBOX).rstrip("/") != SANDBOX:
            raise ValueError("Unrecognized sandbox URL")
        return cls(sandbox_key=env.get("ATLAS_SANDBOX_API_KEY") or env.get("SANDBOX_API_KEY", ""),
                   llm_key=env.get("LLM_API_KEY", ""), provider=env.get("LLM_PROVIDER", "openai"),
                   model=env.get("LLM_MODEL", "gpt-6-luna"), version=env.get("AGENT_VERSION", "dev"),
                   dev_helper=env.get("DEV_APPROVAL_HELPER", "false"))
