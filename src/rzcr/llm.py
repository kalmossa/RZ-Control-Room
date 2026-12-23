"""L'accès aux modèles, par LiteLLM : le même code pour Gemini, Claude, GPT ou un modèle local."""

import asyncio
import json
import logging
import os
import time
from typing import Any, Protocol

from dotenv import load_dotenv
from pydantic import BaseModel

from .config import ROOT, settings

log = logging.getLogger("rzcr")


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any]


class Reply(BaseModel):
    message: dict[str, Any]  # renvoyé tel quel au tour suivant : certains modèles y glissent des signatures
    tool_calls: list[ToolCall]
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0


class Brain(Protocol):
    async def __call__(self, model: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply: ...


class Pace:
    """Espace les appels pour rester sous la limite du fournisseur."""

    def __init__(self, per_minute: int):
        self.gap = 60 / max(per_minute, 1)
        self.next = 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self.lock:
            now = time.monotonic()
            pause = max(0.0, self.next - now)
            self.next = max(now, self.next) + self.gap
        if pause:
            await asyncio.sleep(pause)


class LiteLLMBrain:
    def __init__(self) -> None:
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        import litellm as library  # import lent, inutile aux règles et aux tests

        litellm: Any = library
        # LiteLLM cherche les clés des fournisseurs (GEMINI_API_KEY, ANTHROPIC_API_KEY…) dans l'environnement.
        load_dotenv(ROOT / ".env", override=False)
        litellm.telemetry = False
        litellm.drop_params = True
        litellm.suppress_debug_info = True
        for noisy in ("LiteLLM", "httpx"):  # une ligne par appel, soit 300 par partie
            logging.getLogger(noisy).setLevel(logging.WARNING)
        self.litellm = litellm
        self.pace = Pace(settings().llm_rpm)
        self.unpriced = set[str]()

    async def __call__(self, model: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        await self.pace.wait()
        extra = {"reasoning_effort": settings().llm_reasoning} if settings().llm_reasoning else {}
        response = await self.litellm.acompletion(
            model=model,
            messages=messages,
            tools=tools,
            num_retries=4,
            timeout=settings().llm_timeout,
            max_tokens=settings().llm_max_tokens,
            **extra,
        )
        message = response.choices[0].message
        usage = response.usage
        try:
            cost = self.litellm.completion_cost(completion_response=response, model=model)
        except Exception:  # modèle local, ou trop récent pour la grille de prix
            cost = 0.0
            if not model.startswith("ollama") and model not in self.unpriced:
                self.unpriced.add(model)
                log.warning("Prix inconnu pour %s : coût compté 0 $, et le budget par dossier ne protège plus.", model)
        return Reply(
            message=message.model_dump(exclude_none=True),
            tool_calls=[
                ToolCall(id=c.id, name=c.function.name, arguments=_parse(c.function.arguments))
                for c in message.tool_calls or []
            ],
            tokens_in=usage.prompt_tokens,
            tokens_out=usage.completion_tokens,
            cost_usd=cost,
        )


def _parse(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}
