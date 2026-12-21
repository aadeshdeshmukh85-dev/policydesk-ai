"""Settings are supplied by the operator. Requests cannot change the provider or role."""

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("employee", "finance", "hr", "security")
PEOPLE = {
    "employee": ("Aditi Joshi", "Employee"),
    "finance": ("Kabir Mehta", "Finance reviewer"),
    "hr": ("Mira Shah", "HR manager"),
    "security": ("Dev Rao", "Security analyst"),
}
# Deliberately public personas for the loopback sandbox only.
DEMO_PASSWORD = "PolicyDesk-demo-only"


@dataclass(frozen=True)
class Settings:
    storage: Path
    corpus: Path = ROOT / "policies"
    demo: bool = True
    provider: str = "extract"
    model: str = "qwen2.5:3b"
    region: str = "ap-south-1"
    guardrail: str = ""
    version: str = ""
    embedding: str = ""
    postgres: str = field(default="", repr=False)
    otlp: str = ""
    session_key: str = field(default_factory=lambda: secrets.token_urlsafe(48), repr=False)
    ttl: int = 3600
    secure_cookie: bool = False
    passwords: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if self.provider not in {"extract", "ollama", "bedrock"}:
            raise ValueError("CG_PROVIDER must be extract, ollama or bedrock")
        if self.provider == "bedrock" and (not self.model or self.model == "qwen2.5:3b"):
            raise ValueError("Configure CG_MODEL with a Bedrock model or inference profile ID.")
        if bool(self.guardrail) != bool(self.version) or (
            self.guardrail and self.provider != "bedrock"
        ):
            raise ValueError("Provide both Bedrock guardrail settings, or neither, in bedrock mode.")
        if not self.demo and (
            set(self.passwords) != set(ROLES)
            or any(not 14 <= len(x) <= 256 or x == DEMO_PASSWORD for x in self.passwords.values())
            or len(set(self.passwords.values())) != 4
        ):
            raise ValueError(
                "Private mode requires four distinct CG_PASSWORD_* values of 14 to 256 characters."
            )

    @classmethod
    def load(cls):
        load_dotenv(ROOT / ".env")
        env = os.getenv
        if env("CG_DEMO", "1") not in {"0", "1"}:
            raise ValueError("CG_DEMO must be 0 or 1")
        demo = env("CG_DEMO", "1") == "1"
        return cls(
            storage=Path(env("CG_DATA") or ROOT / ".data") / ("demo" if demo else "private"),
            demo=demo,
            provider=env("CG_PROVIDER", "extract"),
            model=env("CG_MODEL") or "qwen2.5:3b",
            region=env("AWS_REGION", "ap-south-1"),
            guardrail=env("CG_GUARDRAIL", ""),
            version=env("CG_GUARDRAIL_VERSION", ""),
            embedding=env("CG_EMBED_MODEL", ""),
            postgres=env("CG_POSTGRES", ""),
            otlp=env("CG_OTLP", ""),
            secure_cookie=env("CG_SECURE_COOKIE", "0") == "1",
            passwords={} if demo else {r: env("CG_PASSWORD_" + r.upper(), "") for r in ROLES},
        )
