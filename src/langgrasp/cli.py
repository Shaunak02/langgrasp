"""Command line interface."""

from typing import Annotated, NoReturn

import typer

from langgrasp import __version__

app = typer.Typer(
    help="Language-guided robot grasping in simulation.",
    no_args_is_help=True,
    add_completion=False,
)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"langgrasp {__version__}")
        raise typer.Exit


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version", callback=_print_version, is_eager=True, help="Show the version and exit."
        ),
    ] = False,
) -> None:
    pass


def _not_implemented(command: str) -> NoReturn:
    typer.echo(f"langgrasp {command}: not implemented yet", err=True)
    raise typer.Exit(code=1)


@app.command()
def scene() -> None:
    """Generate and render a random tabletop scene."""
    _not_implemented("scene")


@app.command()
def perceive() -> None:
    """Find the object described by a text prompt in a rendered scene."""
    _not_implemented("perceive")


@app.command()
def run() -> None:
    """Run one command end to end: perceive, plan, grasp."""
    _not_implemented("run")


@app.command()
def benchmark() -> None:
    """Evaluate the pipeline over many scenes and commands."""
    _not_implemented("benchmark")
