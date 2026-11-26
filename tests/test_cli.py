import httpx
from typer.testing import CliRunner

from scormsmith import cli
from scormsmith.config import Settings
from scormsmith.doctor import run_doctor

runner = CliRunner()


def _client(models: list[str] | None, fail: bool = False) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            raise httpx.ConnectError("connection refused", request=request)
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": n} for n in models or []]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        llm_model="qwen3.5:9b",
        embed_model="nomic-embed-text",
        alt_llm_model="qwen3:30b-a3b",
    )


def test_help_lists_doctor():
    result = runner.invoke(cli.app, ["--help"])
    assert result.exit_code == 0
    assert "doctor" in result.output


def test_version():
    result = runner.invoke(cli.app, ["--version"])
    assert result.exit_code == 0
    assert "scormsmith" in result.output


def test_doctor_all_required_present():
    report = run_doctor(_settings(), _client(["qwen3.5:9b", "nomic-embed-text:latest"]))
    assert report.ollama_ok
    assert report.ok  # the alternative model is optional
    alt = next(m for m in report.models if not m.required)
    assert not alt.present


def test_doctor_missing_required_model():
    report = run_doctor(_settings(), _client(["qwen3.5:9b"]))
    assert report.ollama_ok
    assert not report.ok
    missing = [m.name for m in report.models if m.required and not m.present]
    assert missing == ["nomic-embed-text"]


def test_doctor_ollama_down():
    report = run_doctor(_settings(), _client(None, fail=True))
    assert not report.ollama_ok
    assert not report.ok
    assert "ConnectError" in (report.ollama_error or "")


def test_doctor_command_exit_code(monkeypatch):
    monkeypatch.setattr(cli, "get_settings", _settings)
    monkeypatch.setattr(cli, "run_doctor", lambda s: run_doctor(s, _client([], fail=True)))
    result = runner.invoke(cli.app, ["doctor"])
    assert result.exit_code == 1
    assert "not reachable" in result.output
