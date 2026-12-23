"""Traces Langfuse (OpenTelemetry). Sans clé dans `.env`, tout est silencieux."""

import logging
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from .config import settings


@lru_cache
def _client() -> Any | None:
    s = settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        return None
    try:
        urllib.request.urlopen(f"{s.langfuse_base_url}/api/public/health", timeout=3).close()  # noqa: S310
    except OSError:
        logging.getLogger("rzcr").warning("Langfuse ne répond pas (%s) : pas de traces.", s.langfuse_base_url)
        return None
    from langfuse import Langfuse

    return Langfuse(public_key=s.langfuse_public_key, secret_key=s.langfuse_secret_key, base_url=s.langfuse_base_url)


class _Silent:
    def update(self, **_: Any) -> None: ...


@contextmanager
def span(name: str, kind: str = "span", **fields: Any) -> Iterator[Any]:
    client = _client()
    if client is None:
        yield _Silent()
        return
    with client.start_as_current_observation(name=name, as_type=kind, **fields) as observation:
        yield observation


def trace_id() -> str | None:
    client = _client()
    return client.get_current_trace_id() if client else None


def score(trace: str | None, name: str, value: float, comment: str = "") -> None:
    client = _client()
    if client and trace:
        client.create_score(trace_id=trace, name=name, value=value, comment=comment)


def flush() -> None:
    client = _client()
    if client:
        client.flush()
