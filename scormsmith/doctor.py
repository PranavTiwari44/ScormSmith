"""Checks that Ollama is running and the models we need are pulled."""

from dataclasses import dataclass, field

import httpx

from scormsmith.config import Settings


@dataclass
class ModelCheck:
    name: str
    role: str
    required: bool
    present: bool


@dataclass
class DoctorReport:
    ollama_host: str
    ollama_ok: bool
    ollama_error: str | None = None
    models: list[ModelCheck] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when Ollama is up and every required model is pulled."""
        return self.ollama_ok and all(m.present for m in self.models if m.required)


def _normalize(name: str) -> str:
    """Ollama treats 'nomic-embed-text' and 'nomic-embed-text:latest' as the same model."""
    return name if ":" in name else f"{name}:latest"


def run_doctor(settings: Settings, client: httpx.Client | None = None) -> DoctorReport:
    report = DoctorReport(ollama_host=settings.ollama_host, ollama_ok=False)
    wanted = [
        (settings.llm_model, "LLM", True),
        (settings.embed_model, "embeddings", True),
    ]
    if settings.alt_llm_model:
        wanted.append((settings.alt_llm_model, "alternative LLM (evals)", False))

    own_client = client is None
    client = client or httpx.Client(timeout=5)
    try:
        resp = client.get(f"{settings.ollama_host.rstrip('/')}/api/tags")
        resp.raise_for_status()
        pulled = {_normalize(m["name"]) for m in resp.json().get("models", [])}
        report.ollama_ok = True
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        report.ollama_error = f"{type(exc).__name__}: {exc}"
        pulled = set()
    finally:
        if own_client:
            client.close()

    report.models = [
        ModelCheck(name=name, role=role, required=required, present=_normalize(name) in pulled)
        for name, role, required in wanted
    ]
    return report
