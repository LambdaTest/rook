"""LLM providers behind one interface, chosen by LLM_PROVIDER.

- claude_cli (default): `claude -p` with the Ledger MCP server; Claude Code runs the tool loop.
- claude: Anthropic SDK native tool use, our own loop (max 6 steps).
- glm: OpenAI-compatible tool calling against GLM_BASE_URL, our own loop (max 6 steps).
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
from dataclasses import dataclass, field

from agent import tools
from agent.prompt import SYSTEM_PROMPT
from config import ROOT, resolve_claude_executable, settings

MAX_STEPS = 6
CLI_TIMEOUT_S = 120


class ProviderError(RuntimeError):
    pass


@dataclass
class TurnRequest:
    session_id: str
    turn_id: str
    user_id: str
    message: str
    claude_session_id: str | None = None
    state: dict = field(default_factory=dict)  # provider-owned conversation state (API providers)

    @property
    def ctx(self) -> tools.ToolContext:
        return tools.ToolContext(self.session_id, self.turn_id, self.user_id)


@dataclass
class TurnResult:
    answer: str
    claude_session_id: str | None = None
    state: dict | None = None
    meta: dict = field(default_factory=dict)


class Provider:
    name = "base"

    async def run(self, req: TurnRequest) -> TurnResult:  # pragma: no cover - interface
        raise NotImplementedError


# ---------------------------------------------------------------- claude_cli

class ClaudeCliProvider(Provider):
    name = "claude_cli"
    _lock = asyncio.Lock()  # one `claude -p` at a time

    def __init__(self) -> None:
        from agent.mcp_server import write_config

        self.exe = resolve_claude_executable(settings().claude_cli_path)
        self.mcp_config = write_config()

    def build_args(self, resume_id: str | None) -> list[str]:
        args = [self.exe, "-p", "--output-format", "json",
                "--mcp-config", str(self.mcp_config), "--strict-mcp-config",
                "--allowedTools", "mcp__ledger__*",
                "--tools", "",  # no built-in tools (Bash, Read, ...); only the Ledger MCP tools
                "--append-system-prompt", SYSTEM_PROMPT]
        if resume_id:
            args += ["--resume", resume_id]
        return args

    def build_env(self, req: TurnRequest) -> dict:
        env = os.environ.copy()
        env.update({"LEDGER_USER_ID": req.user_id, "LEDGER_SESSION_ID": req.session_id,
                    "LEDGER_TURN_ID": req.turn_id, "DB_PATH": str(settings().db_path)})
        return env

    def _call(self, args: list[str], env: dict, message: str) -> subprocess.CompletedProcess:
        # The message goes in on stdin, so text such as "--help" can never be parsed as a flag.
        return subprocess.run(args, input=message, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", cwd=str(ROOT), env=env, timeout=CLI_TIMEOUT_S)

    async def run(self, req: TurnRequest) -> TurnResult:
        env = self.build_env(req)
        async with self._lock:
            try:
                proc = await asyncio.to_thread(self._call, self.build_args(req.claude_session_id), env, req.message)
                if req.claude_session_id and proc.returncode != 0 and "No conversation found" in (proc.stdout + proc.stderr):
                    proc = await asyncio.to_thread(self._call, self.build_args(None), env, req.message)
            except subprocess.TimeoutExpired:
                raise ProviderError(f"claude -p timed out after {CLI_TIMEOUT_S}s") from None
            except OSError as e:
                raise ProviderError(f"could not start claude: {e}") from None
        return self.parse(proc.stdout, proc.stderr, proc.returncode)

    @staticmethod
    def parse(stdout: str, stderr: str, returncode: int) -> TurnResult:
        try:
            data = json.loads(stdout.strip().splitlines()[-1]) if stdout.strip() else None
        except (json.JSONDecodeError, IndexError):
            data = None
        if not isinstance(data, dict):
            tail = (stderr or stdout or "").strip()[-600:]
            raise ProviderError(f"claude -p failed (exit {returncode}): {tail or 'no output'}")
        if data.get("is_error") or data.get("subtype") not in (None, "success"):
            raise ProviderError(f"claude -p returned an error ({data.get('subtype')}): {str(data.get('result'))[:600]}")
        return TurnResult(answer=str(data.get("result") or "").strip(), claude_session_id=data.get("session_id"),
                          meta={"num_turns": data.get("num_turns"), "duration_ms": data.get("duration_ms"),
                                "total_cost_usd": data.get("total_cost_usd")})


# ---------------------------------------------------------------- claude (Anthropic SDK)

class ClaudeApiProvider(Provider):
    name = "claude"

    def __init__(self) -> None:
        import anthropic

        s = settings()
        self.model = s.claude_model
        self.client = anthropic.AsyncAnthropic(api_key=s.anthropic_api_key)

    async def _create(self, messages: list, tool_choice: dict | None = None):
        kwargs = dict(model=self.model, max_tokens=16000, system=SYSTEM_PROMPT, tools=tools.TOOL_SPECS,
                      messages=messages, thinking={"type": "adaptive"}, output_config={"effort": "medium"},
                      # Refusal fallbacks: the API reroutes a refused request by category.
                      betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
        return await self.client.beta.messages.create(**kwargs)

    async def run(self, req: TurnRequest) -> TurnResult:
        import anthropic

        messages = list(req.state.get("messages", [])) + [{"role": "user", "content": req.message}]
        answer = None
        try:
            for _ in range(MAX_STEPS):
                resp = await self._create(messages)
                if resp.stop_reason == "refusal":
                    answer = "I can't help with that request."
                    break
                messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content]})
                uses = [b for b in resp.content if b.type == "tool_use"]
                if resp.stop_reason != "tool_use" or not uses:
                    answer = "".join(b.text for b in resp.content if b.type == "text").strip()
                    break
                results = []
                for b in uses:
                    out = await asyncio.to_thread(tools.execute, b.name, dict(b.input or {}), req.ctx)
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str),
                                    "is_error": "error" in out})
                messages.append({"role": "user", "content": results})
            if answer is None:  # step limit reached: ask for a final answer without more tools
                resp = await self._create(messages, tool_choice={"type": "none"})
                messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content]})
                answer = "".join(b.text for b in resp.content if b.type == "text").strip()
        except anthropic.AuthenticationError as e:
            raise ProviderError(f"Anthropic API authentication failed: {e}") from None
        except anthropic.RateLimitError as e:
            raise ProviderError(f"Anthropic API rate limited: {e}") from None
        except anthropic.APIStatusError as e:
            raise ProviderError(f"Anthropic API error {e.status_code}: {e}") from None
        except anthropic.APIConnectionError as e:
            raise ProviderError(f"Could not reach the Anthropic API: {e}") from None
        return TurnResult(answer=answer, state={"messages": messages})


# ---------------------------------------------------------------- glm (OpenAI-compatible)

class GlmProvider(Provider):
    name = "glm"

    def __init__(self) -> None:
        from openai import AsyncOpenAI

        s = settings()
        self.model = s.glm_model
        self.client = AsyncOpenAI(api_key=s.zai_api_key, base_url=s.glm_base_url)
        self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                         "parameters": t["input_schema"]}} for t in tools.TOOL_SPECS]

    async def run(self, req: TurnRequest) -> TurnResult:
        import openai

        messages = list(req.state.get("messages") or [{"role": "system", "content": SYSTEM_PROMPT}])
        messages.append({"role": "user", "content": req.message})
        answer = None
        try:
            for _ in range(MAX_STEPS):
                resp = await self.client.chat.completions.create(model=self.model, messages=messages, tools=self.tools)
                msg = resp.choices[0].message
                messages.append(msg.model_dump(exclude_none=True))
                if not msg.tool_calls:
                    answer = (msg.content or "").strip()
                    break
                for call in msg.tool_calls:
                    try:
                        args = json.loads(call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        out = {"error": "tool arguments were not valid JSON"}
                    else:
                        out = await asyncio.to_thread(tools.execute, call.function.name, args, req.ctx)
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(out, default=str)})
            if answer is None:
                resp = await self.client.chat.completions.create(model=self.model, messages=messages, tools=self.tools,
                                                                 tool_choice="none")
                msg = resp.choices[0].message
                messages.append(msg.model_dump(exclude_none=True))
                answer = (msg.content or "").strip()
        except openai.APIError as e:
            raise ProviderError(f"GLM API error: {e}") from None
        return TurnResult(answer=answer, state={"messages": messages})


REGISTRY: dict[str, type[Provider]] = {"claude_cli": ClaudeCliProvider, "claude": ClaudeApiProvider, "glm": GlmProvider}
_instances: dict[str, Provider] = {}


def get_provider(name: str | None = None) -> Provider:
    name = name or settings().llm_provider
    if name not in REGISTRY:
        raise ProviderError(f"Unknown provider '{name}'")
    if name not in _instances:
        _instances[name] = REGISTRY[name]()
    return _instances[name]
