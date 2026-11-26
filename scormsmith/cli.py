"""Command line interface."""

import typer

from scormsmith import __version__
from scormsmith.config import get_settings
from scormsmith.doctor import run_doctor

app = typer.Typer(
    help="Turn PDF, DOCX and PPTX documents into interactive SCORM 1.2 courses.",
    no_args_is_help=True,
)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"scormsmith {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", callback=_version, is_eager=True, help="Show the version and exit."
    ),
) -> None:
    """ScormSmith command line."""


@app.command()
def doctor() -> None:
    """Check that Ollama is running and the models are pulled."""
    settings = get_settings()
    report = run_doctor(settings)

    if report.ollama_ok:
        typer.secho(f"[ok]      Ollama is running at {report.ollama_host}", fg="green")
    else:
        typer.secho(f"[missing] Ollama is not reachable at {report.ollama_host}", fg="red")
        typer.echo(f"          {report.ollama_error}")
        typer.echo("          Start it with: ollama serve")

    if report.ollama_ok:
        for m in report.models:
            if m.present:
                typer.secho(f"[ok]      {m.role}: {m.name}", fg="green")
            elif m.required:
                typer.secho(f"[missing] {m.role}: {m.name}", fg="red")
                typer.echo(f"          Pull it with: ollama pull {m.name}")
            else:
                typer.secho(f"[optional] {m.role}: {m.name} is not pulled", fg="yellow")
                typer.echo(f"          Pull it with: ollama pull {m.name}")

    typer.echo(f"num_ctx = {settings.num_ctx}, work dir = {settings.work_dir}")
    if report.ok:
        typer.secho("Everything needed is ready.", fg="green")
    else:
        typer.secho("Some things are missing (see above).", fg="red")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
