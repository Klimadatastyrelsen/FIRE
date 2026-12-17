"""
Hovedindgang for kommondolinjeinterface til FIRE.
"""
import importlib.metadata

import click

import fire


class EntryPointGroup(click.Group):
    def __init__(self, *args, entry_points=(), **kwargs):
        super().__init__(*args, **kwargs)
        self._entry_points = {}
        for ep in entry_points:
            if ep.name in self._entry_points:
                raise ValueError(f"Duplicate FIRE command entry point: {ep.name!r}")
            self._entry_points[ep.name] = ep

    def list_commands(self, ctx):
        return sorted(
            set(super().list_commands(ctx)) | self._entry_points.keys()
        )

    def get_command(self, ctx, cmd_name):
        command = super().get_command(ctx, cmd_name)
        if command is not None:
            return command

        ep = self._entry_points.get(cmd_name)
        if ep is None:
            return None

        try:
            command = ep.load()
        except Exception as exc:
            raise click.ClickException(
                f"Kunne ikke indlæse kommandoen {cmd_name!r} ({ep.value}): {exc}"
            ) from exc

        if not isinstance(command, click.Command):
            raise click.ClickException(
                f"Entry point {ep.value!r} er ikke en Click-kommando."
            )

        self.add_command(command, name=cmd_name)
        return command


@click.group(
    cls=EntryPointGroup,
    entry_points=importlib.metadata.entry_points(group="fire.cli.fire_commands"),
    context_settings={"auto_envvar_prefix": "FIRE"},
)
@click.help_option(help="Vis denne hjælpetekst")
@click.version_option(
    version=fire.__version__, prog_name="fire", help="Vis versionsnummer"
)
def fire_cmd():
    """🔥 Kommandolinjeadgang til FIRE."""