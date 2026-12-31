"""Settings for Ledger, loaded from .env with python-dotenv.

Settings are read from the environment on every call to ``settings()`` so tests
(and the MCP subprocess) can point DB_PATH somewhere else without re-importing.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)

PROVIDERS = ("claude_cli", "claude", "glm")


class ConfigError(RuntimeError):
    """Raised when the chosen provider is missing something it needs."""


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    claude_cli_path: str
    anthropic_api_key: str
    claude_model: str
    zai_api_key: str
    glm_model: str
    glm_base_url: str
    db_path: Path
    data_seed: int
    planted_bugs: bool
    host: str
    port: int
    public_url: str


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else (ROOT / p).resolve()


def settings() -> Settings:
    return Settings(
        llm_provider=_env("LLM_PROVIDER", "claude_cli").lower(),
        claude_cli_path=_env("CLAUDE_CLI_PATH", "claude"),
        anthropic_api_key=_env("ANTHROPIC_API_KEY"),
        claude_model=_env("CLAUDE_MODEL", "claude-opus-5-5"),
        zai_api_key=_env("ZAI_API_KEY"),
        glm_model=_env("GLM_MODEL", "glm-5.4"),
        glm_base_url=_env("GLM_BASE_URL", "https://api.z.ai/api/paas/v4"),
        db_path=_resolve(_env("DB_PATH", "./ledger.db")),
        data_seed=int(_env("DATA_SEED", "42")),
        planted_bugs=_env("PLANTED_BUGS", "off").lower() in ("on", "1", "true", "yes"),
        host=_env("HOST", "127.0.0.1"),
        port=int(_env("PORT", "8000")),
        public_url=_env("PUBLIC_URL"),
    )


def resolve_claude_executable(cli_path: str) -> str:
    """Return a directly executable path for the claude CLI.

    On Windows npm installs a ``claude.cmd`` shim. Running a .cmd goes through
    cmd.exe, which would re-parse user text, so we follow the shim to the real
    executable it calls.
    """
    found = shutil.which(cli_path)
    if not found:
        raise ConfigError(
            f"LLM_PROVIDER=claude_cli but '{cli_path}' is not on PATH. "
            "Install Claude Code (npm i -g @anthropic-ai/claude-code) or set CLAUDE_CLI_PATH."
        )
    if found.lower().endswith((".cmd", ".bat")):
        shim_dir = Path(found).parent
        text = Path(found).read_text(errors="ignore")
        for candidate in (
            shim_dir / "node_modules/@anthropic-ai/claude-code/bin/claude.exe",
            shim_dir / "node_modules/@anthropic-ai/claude-code/bin/claude",
        ):
            if candidate.exists() and candidate.name in text:
                return str(candidate)
        raise ConfigError(f"Could not find the executable behind {found}; set CLAUDE_CLI_PATH to claude.exe.")
    return found


def validate_provider(s: Settings | None = None) -> str:
    """Check only what the chosen provider needs. Returns a short status line."""
    s = s or settings()
    if s.llm_provider not in PROVIDERS:
        raise ConfigError(f"LLM_PROVIDER must be one of {PROVIDERS}, got '{s.llm_provider}'.")
    if s.llm_provider == "claude_cli":
        exe = resolve_claude_executable(s.claude_cli_path)
        try:
            out = subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True, timeout=30)
            status = json.loads(out.stdout or "{}")
        except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as e:
            raise ConfigError(f"Could not read `claude auth status`: {e}") from e
        if not status.get("loggedIn"):
            raise ConfigError("`claude` is installed but not logged in. Run `claude auth login` (or `claude` then /login).")
        return f"claude_cli ok ({status.get('authMethod', 'unknown auth')})"
    if s.llm_provider == "claude":
        if not s.anthropic_api_key:
            raise ConfigError("LLM_PROVIDER=claude needs ANTHROPIC_API_KEY in .env.")
        return f"claude ok (model {s.claude_model})"
    if not s.zai_api_key:
        raise ConfigError("LLM_PROVIDER=glm needs ZAI_API_KEY in .env.")
    return f"glm ok (model {s.glm_model})"
