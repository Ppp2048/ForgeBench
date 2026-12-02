"""Anchored feature generation for the pinned Click CLI-library profile."""

from textwrap import dedent

from ...click_features import CLICK_URL, FEATURES
from ..edits import Edit, Plan

NAME = "click-cli"


def applies(tree, intel, candidate):
    repository = intel.manifest["repository"]
    if (repository.get("remote_url") or "").removesuffix(".git") != CLICK_URL:
        return None, "not the supported pallets/click repository"
    feature = next((feature for feature in FEATURES if feature.pattern == candidate["pattern"]), None)
    if feature is None or feature.target not in intel.symbols or not (tree / feature.file).is_file():
        return None, "Click feature source anchor is unavailable"
    return feature, None


def iso8601(feature):
    path = feature.file
    return [
        Edit(path, "replace",
             "    def __init__(self, formats: cabc.Sequence[str] | None = None):\n",
             "    def __init__(\n"
             "        self, formats: cabc.Sequence[str] | None = None, *, allow_iso8601: bool = False\n"
             "    ):\n"
             "        self.allow_iso8601 = allow_iso8601\n"),
        Edit(path, "insert_before", "        formats_str = \", \".join(map(repr, self.formats))\n", """        if self.allow_iso8601 and isinstance(value, str):
            iso_value = value[:-1] + "+00:00" if value.endswith("Z") else value
            try:
                return datetime.fromisoformat(iso_value)
            except ValueError:
                pass

"""),
    ], r"""
        from datetime import datetime, timedelta

        import click
        import pytest


        def test_primary():
            value = click.DateTime(allow_iso8601=True).convert(
                "2026-11-07T08:09:10.024+05:30", None, None
            )
            assert value.utcoffset() == timedelta(hours=5, minutes=30)
            assert value.microsecond == 24000


        def test_boundary():
            type_ = click.DateTime(formats=["%d/%m/%Y"], allow_iso8601=True)
            assert type_.convert("07/11/2026", None, None).month == 11
            assert type_.convert("2026-11-07T00:00:00Z", None, None).utcoffset() == timedelta(0)
            existing = datetime(2026, 11, 7)
            assert type_.convert(existing, None, None) is existing
            with pytest.raises(click.BadParameter, match="not-a-dateZ"):
                type_.convert("not-a-dateZ", None, None)
            with pytest.raises(click.BadParameter):
                type_.convert("2026-11-07T00:00:00z", None, None)
            with pytest.raises(click.BadParameter):
                click.DateTime().convert("2026-11-07T08:09:10+05:30", None, None)
    """, [
        ("ignore-offset", "return datetime.fromisoformat(iso_value)",
         "return datetime.fromisoformat(iso_value).replace(tzinfo=None)"),
        ("use-date-only", "return datetime.fromisoformat(iso_value)",
         "return datetime.fromisoformat(iso_value[:10])"),
    ]


def prefix_help(feature):
    path = feature.file
    region = ("class Group(Command):", "class _MultiCommand")
    return [
        Edit(path, "insert_after", "        result_callback: t.Callable[..., t.Any] | None = None,\n",
             "        *,\n        help_group_by_prefix: bool = False,\n", within=region),
        Edit(path, "insert_after", "        self.commands = commands\n",
             "        self.help_group_by_prefix = help_group_by_prefix\n", within=region),
        Edit(path, "insert_before", "            rows = []\n", """            if self.help_group_by_prefix:
                sections: dict[str, list[tuple[str, str]]] = {}
                for name, command in commands:
                    prefix, separator, suffix = name.partition("-")
                    section = prefix if separator and suffix else ""
                    sections.setdefault(section, []).append(
                        (name, command.get_short_help_str(limit))
                    )
                for section, entries in sections.items():
                    heading = _("Commands") if not section else _("Commands ({prefix})").format(prefix=section)
                    with formatter.section(heading):
                        formatter.write_dl(entries)
                return

""", within=region),
    ], r"""
        import click
        from click.testing import CliRunner


        def make_cli():
            @click.group(help_group_by_prefix=True)
            def cli():
                pass

            @cli.command("cache-clear")
            def clear():
                click.echo("cleared")

            @cli.command("db-backup")
            def backup():
                pass

            @cli.command("cache-list")
            def list_cache():
                pass

            @cli.command("status")
            def status():
                pass

            @cli.command("cache-secret", hidden=True)
            def hidden():
                pass

            return cli


        def test_primary():
            view = CliRunner().invoke(make_cli(), ["--help"])
            assert view.exit_code == 0
            assert "Commands (cache):\n  cache-clear" in view.output
            assert "Commands (db):\n  db-backup" in view.output
            assert "cache-list" in view.output
            assert view.output.index("Commands (cache)") < view.output.index("Commands (db)")


        def test_boundary():
            runner = CliRunner()
            cli = make_cli()
            help_result = runner.invoke(cli, ["--help"])
            assert "Commands:\n  status" in help_result.output
            assert "cache-secret" not in help_result.output
            assert runner.invoke(cli, ["cache-clear"]).output == "cleared\n"
    """, [
        ("discard-prefix", 'section = prefix if separator and suffix else ""', 'section = ""'),
        ("strip-full-name", "(name, command.get_short_help_str(limit))", "(suffix, command.get_short_help_str(limit))"),
    ]


def confirm_budget(feature):
    path = feature.file
    region = ("def confirm(\n", "\ndef get_pager_file(")
    return [
        Edit(path, "insert_after", "    err: bool = False,\n",
             "    *,\n    max_attempts: int | None = None,\n", within=region),
        Edit(path, "insert_before", "    prompt = _build_prompt(\n", """    if max_attempts is not None and max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    invalid_attempts = 0
""", within=region),
        Edit(path, "insert_after", '            echo(_("Error: invalid input"), err=err)\n', """            invalid_attempts += 1
            if max_attempts is not None and invalid_attempts >= max_attempts:
                raise Abort()
""", within=region),
    ], r"""
        import click
        import pytest
        from click.testing import CliRunner


        @click.command()
        def cli():
            click.echo(click.confirm("Continue?", default=None, max_attempts=2))


        def test_primary():
            result = CliRunner().invoke(cli, input="wrong\nalso wrong\ny\n", standalone_mode=False)
            assert isinstance(result.exception, click.Abort)
            assert result.output.count("Continue?") == 2
            assert result.output.count("Error: invalid input") == 2


        def test_boundary():
            result = CliRunner().invoke(cli, input="wrong\ny\n")
            assert result.exit_code == 0
            assert result.output.endswith("True\n")
            with pytest.raises(ValueError, match="max_attempts"):
                click.confirm("Continue?", max_attempts=0)
            with pytest.raises(ValueError, match="max_attempts"):
                click.confirm("Continue?", max_attempts=-1)
            eof = CliRunner().invoke(cli, input="", standalone_mode=False)
            assert isinstance(eof.exception, click.Abort)
    """, [
        ("one-extra-attempt", "invalid_attempts >= max_attempts", "invalid_attempts > max_attempts"),
        ("one-fewer-attempt", "invalid_attempts >= max_attempts", "invalid_attempts >= max_attempts - 1"),
    ]


def parameter_sources(feature):
    path = feature.file
    return [
        Edit(path, "insert_before", "\n\nclass Command:\n", """

    def get_parameter_sources(
        self, *, source: ParameterSource | None = None
    ) -> dict[str, ParameterSource]:
        if source is None:
            return dict(self._parameter_source)
        return {
            name: value
            for name, value in self._parameter_source.items()
            if value == source
        }
"""),
    ], r"""
        import click
        from click.testing import CliRunner


        def test_primary():
            @click.command()
            @click.option("--port", type=int, default=80)
            @click.option("--host", default="localhost")
            @click.pass_context
            def command(ctx, port, host):
                sources = ctx.get_parameter_sources()
                click.echo(sources["port"].name)
                click.echo(sources["host"].name)

            result = CliRunner().invoke(command, ["--port", "80"])
            assert result.exit_code == 0
            assert result.output == "COMMANDLINE\nDEFAULT\n"


        def test_boundary():
            context = click.Context(click.Command("example"))
            assert context.get_parameter_sources() == {}
            context.set_parameter_source("port", click.core.ParameterSource.COMMANDLINE)
            context.set_parameter_source("host", click.core.ParameterSource.DEFAULT)
            filtered = context.get_parameter_sources(source=click.core.ParameterSource.DEFAULT)
            assert filtered == {
                "host": click.core.ParameterSource.DEFAULT
            }
            filtered.clear()
            assert context.get_parameter_source("host") is click.core.ParameterSource.DEFAULT
            copied = context.get_parameter_sources()
            assert copied == {
                "port": click.core.ParameterSource.COMMANDLINE,
                "host": click.core.ParameterSource.DEFAULT,
            }
            copied.clear()
            assert context.get_parameter_source("port") is click.core.ParameterSource.COMMANDLINE
            assert context.get_parameter_sources(source=click.core.ParameterSource.ENVIRONMENT) == {}
    """, [
        ("return-mutable-state", "return dict(self._parameter_source)", "return self._parameter_source"),
        ("exclude-selected-source", "if value == source", "if value != source"),
        ("discard-unfiltered-sources", "return dict(self._parameter_source)", "return {}"),
    ]


def echo_terminator(feature):
    path = feature.file
    region = ("def echo(\n", "\ndef _get_binary_stream(")
    return [
        Edit(path, "insert_after", "    color: bool | None = None,\n",
             "    *,\n    end: str | bytes | None = None,\n", within=region),
        Edit(path, "replace", '    if nl:\n        if isinstance(out, str):\n            out += "\\n"\n        else:\n            out += b"\\n"\n',
             """    if nl:
        terminator = "\\n" if end is None else end
        if isinstance(out, str):
            out += terminator.decode("utf-8") if isinstance(terminator, bytes) else terminator
        else:
            out += terminator.encode("utf-8") if isinstance(terminator, str) else terminator
""", within=region),
    ], r"""
        import io

        import click
        import pytest


        def test_primary():
            stream = io.StringIO()
            click.echo("record", file=stream, end=";")
            click.echo("second", file=stream, end=b"|")
            assert stream.getvalue() == "record;second|"


        def test_boundary():
            stream = io.BytesIO()
            click.echo(b"record", file=stream, end=b"\0")
            click.echo(b"second", file=stream, nl=False, end=b"|")
            click.echo(b"third", file=stream, end="é")
            assert stream.getvalue() == b"record\0secondthird" + "é".encode()
            text = io.StringIO()
            click.echo("", file=text, end="")
            assert text.getvalue() == ""
            with pytest.raises(UnicodeDecodeError):
                click.echo("text", file=text, end=b"\xff")
    """, [
        ("discard-terminator", 'terminator = "\\n" if end is None else end', 'terminator = "\\n"'),
        ("ignore-no-newline", 'if nl:\n        terminator =', 'if True:\n        terminator ='),
    ]


def _plan(feature, implementation):
    edits, tests, variants = implementation(feature)
    test_path = f"tests/test_{feature.pattern.replace('-', '_')}.py"
    test_names = ["test_primary", "test_boundary"]
    criteria = [
        {"id": f"AC{i}", "given": given, "when": when, "then": then, "source": "Click behavior recipe"}
        for i, (given, when, then) in enumerate(feature.criteria, 1)
    ]
    return Plan(
        adapter=NAME,
        spec={
            "title": feature.title,
            "problem_statement": feature.problem,
            "interface": {"python": feature.interface},
            "requirements": [case[2] for case in feature.criteria] + [feature.preserves],
            "acceptance_criteria": criteria,
            "non_functional": ["Use the existing dependency and test setup."],
            "edge_cases": [feature.criteria[-1][2]],
            "out_of_scope": ["Changes to unrelated Click interfaces."],
            "preserve": [feature.preserves, "Keep all original regression tests green."],
            "decisions": [{"topic": "Compatibility", "choice": feature.preserves, "basis": "new opt-in behavior"}],
        },
        edits=edits,
        test_files={test_path: dedent(tests).lstrip()},
        feature_selection=[test_path],
        ac_tests={f"AC{i}": [name] for i, name in enumerate(test_names, 1)},
        defects=[{
            "name": name, "path": feature.file, "find": find, "replace": replacement,
            "description": name.replace("-", " "),
        } for name, find, replacement in variants],
        test_kinds={name: ["feature"] for name in test_names},
    )


PATTERNS = {
    "click-iso8601": lambda feature, _: _plan(feature, iso8601),
    "click-prefix-help": lambda feature, _: _plan(feature, prefix_help),
    "click-confirm-budget": lambda feature, _: _plan(feature, confirm_budget),
    "click-parameter-sources": lambda feature, _: _plan(feature, parameter_sources),
    "click-echo-terminator": lambda feature, _: _plan(feature, echo_terminator),
}
