"""Runtime helpers for command-line experiments."""

import json
import os
import random
import re
import sys
import time
from typing import Optional

import numpy as np

from .config import APIConfig


def summarize_api_exception(exc: Exception, max_len: int = 260) -> str:
    """Return a compact API error summary without dumping provider HTML pages."""
    text = str(exc)
    compact = re.sub(r"\s+", " ", text).strip()
    lowered = compact.lower()
    if (
        "edgeone" in lowered
        or "statuscode>567" in lowered
        or "statusCode>567" in compact
        or "security policy" in lowered
        or "access restricted" in lowered
    ):
        return f"{exc.__class__.__name__}: provider gateway/WAF blocked the request (EdgeOne 567)"
    if "<!doctype html" in lowered or "<html" in lowered:
        return f"{exc.__class__.__name__}: provider returned an HTML error page"
    if len(compact) > max_len:
        compact = compact[:max_len].rstrip() + "..."
    return f"{exc.__class__.__name__}: {compact}"


def configure_console_encoding() -> None:
    """Prefer UTF-8 console streams on Windows to avoid CrewAI log errors."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def build_api_config(args) -> APIConfig:
    """Build API configuration from CLI args and environment variables."""
    return APIConfig(
        api_key=(
            getattr(args, "api_key", None)
            or os.getenv("SAFE_A2A_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or ""
        ),
        api_base=(
            getattr(args, "api_base", None)
            or os.getenv("SAFE_A2A_API_BASE")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.chatanywhere.tech/v1"
        ),
        model=(
            getattr(args, "model", None)
            or os.getenv("SAFE_A2A_MODEL")
            or "gpt-4o-mini"
        ),
    )


def prepare_crewai_environment(args) -> None:
    """Keep CrewAI cache, token, and storage files under output_dir by default."""
    output_dir = os.path.abspath(getattr(args, "output_dir", "./results"))
    crewai_storage_dir = (
        getattr(args, "crewai_storage_dir", None)
        or os.path.join(output_dir, "crewai_storage")
    )
    local_appdata = (
        getattr(args, "local_appdata", None)
        or os.path.join(output_dir, "localappdata")
    )

    os.environ["CREWAI_STORAGE_DIR"] = os.path.abspath(crewai_storage_dir)
    os.environ["LOCALAPPDATA"] = os.path.abspath(local_appdata)
    os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

    os.makedirs(os.environ["CREWAI_STORAGE_DIR"], exist_ok=True)
    os.makedirs(os.environ["LOCALAPPDATA"], exist_ok=True)

    trace_pref_path = os.path.join(os.environ["CREWAI_STORAGE_DIR"], ".crewai_user.json")
    if not os.path.exists(trace_pref_path):
        with open(trace_pref_path, "w", encoding="utf-8") as f:
            json.dump(
                {"first_execution_done": True, "trace_consent": False},
                f,
                indent=2,
            )


def print_api_config(config: APIConfig) -> None:
    """Print non-sensitive API config details."""
    key_status = "set" if config.api_key else "missing"
    print(f"API config: model={config.model}, base={config.api_base}, key={key_status}")


def require_api_key(config: APIConfig, framework: str) -> None:
    """Fail early when real API mode has no key configured."""
    if not config.api_key:
        raise ValueError(
            f"{framework} real API mode requires an API key. "
            "Pass --api_key or set SAFE_A2A_API_KEY / OPENAI_API_KEY."
        )


def check_api_connectivity(
    config: APIConfig,
    framework: str,
    timeout: float = 20.0,
    retries: int = 3,
    retry_delay: float = 2.0,
) -> None:
    """Run a tiny API request before starting a real framework experiment."""
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("openai package is required for real API mode.") from exc

    client = OpenAI(
        api_key=config.api_key,
        base_url=config.api_base,
        timeout=timeout,
        max_retries=0,
    )
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            client.chat.completions.create(
                model=config.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                temperature=0,
            )
            print(f"{framework} API preflight passed.")
            return
        except Exception as exc:
            last_exc = exc
            summary = summarize_api_exception(exc)
            print(
                f"{framework} API preflight attempt {attempt}/{retries} failed: "
                f"{summary}"
            )
            if attempt < retries:
                time.sleep(retry_delay)

    summary = summarize_api_exception(last_exc)
    raise RuntimeError(
        f"{framework} API preflight failed after {retries} attempts. "
        f"model={config.model}, base={config.api_base}, "
        f"error={summary}"
    ) from last_exc


def find_scenario(name: str) -> Optional[str]:
    """Find a scenario by name or explicit path."""
    candidate_paths = [
        f"scenarios/{name}.json",
        f"data/scenarios/{name}.json",
        f"./scenarios/{name}.json",
        name,
    ]
    for path in candidate_paths:
        if os.path.exists(path):
            return path
    return None


def set_random_seed(seed: Optional[int]) -> None:
    """Set Python and NumPy random seeds when requested."""
    if seed is None:
        return
    random.seed(seed)
    np.random.seed(seed)
    print(f"Random seed set to: {seed}")
