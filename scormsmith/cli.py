"""Command line interface."""

import logging
from pathlib import Path

import typer

from scormsmith import __version__
from scormsmith.chunk.stage import chunk_course
from scormsmith.config import get_settings
from scormsmith.doctor import run_doctor
from scormsmith.parse.base import ParseError, Parser, check_supported
from scormsmith.parse.stage import parse_files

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
    # Our own stage logs (what was done, how long it took); keep library logs quiet.
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("scormsmith").setLevel(logging.INFO)


def _make_parser() -> Parser:
    from scormsmith.parse.docling_parser import DoclingParser

    return DoclingParser()


@app.command()
def parse(
    files: list[Path] = typer.Argument(..., help="PDF, DOCX or PPTX files, in course order."),
    course: str = typer.Option(..., "--course", "-c", help="Course name (folder under work/)."),
) -> None:
    """Parse documents into work/<course>/document.json."""
    course_dir = get_settings().course_dir(course)
    try:
        for path in files:  # check first, so a bad path fails before Docling's slow start-up
            check_supported(path)
        doc_set = parse_files(files, course_dir, _make_parser())
    except ParseError as exc:
        typer.secho(str(exc), fg="red")
        raise typer.Exit(code=1) from exc

    for doc in doc_set.documents:
        typer.echo(f"{doc.id}  {doc.source_file}: {doc.title!r}, {len(doc.sections)} sections")
        for s in doc.sections:
            extras = []
            if s.tables:
                extras.append(f"{len(s.tables)} table(s)")
            if s.images:
                extras.append(f"{len(s.images)} image(s)")
            suffix = f"  [{', '.join(extras)}]" if extras else ""
            typer.echo(f"    {s.id}  {'  ' * (s.level - 1)}{s.heading}{suffix}")
    typer.secho(f"Wrote {course_dir / 'document.json'}", fg="green")


@app.command()
def chunk(
    course: str = typer.Option(..., "--course", "-c", help="Course name (folder under work/)."),
) -> None:
    """Split parsed sections into searchable chunks: work/<course>/chunks.json."""
    settings = get_settings()
    course_dir = settings.course_dir(course)
    if not (course_dir / "document.json").is_file():
        typer.secho(f"No document.json in {course_dir}.", fg="red")
        typer.echo(f"Run this first: scormsmith parse <files> --course {course}")
        raise typer.Exit(code=1)

    chunk_set = chunk_course(course_dir, settings.chunk_max_tokens, settings.chunk_overlap_tokens)
    chunks = chunk_set.chunks
    tables = sum(1 for c in chunks if c.kind == "table")
    sections = len({c.section_id for c in chunks})
    biggest = max((c.token_estimate for c in chunks), default=0)
    typer.echo(
        f"{len(chunks)} chunks ({len(chunks) - tables} text, {tables} table) "
        f"from {sections} sections; largest ~{biggest} tokens (cap {settings.chunk_max_tokens})"
    )
    typer.secho(f"Wrote {course_dir / 'chunks.json'}", fg="green")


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
