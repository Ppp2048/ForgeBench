"""Behavior recipes for the supported Click CLI-library profile."""

from dataclasses import dataclass

CLICK_URL = "https://github.com/pallets/click"


@dataclass(frozen=True)
class ClickFeature:
    pattern: str
    module: str
    symbol: str
    category: str
    title: str
    problem: str
    interface: str
    capability: str
    criteria: tuple[tuple[str, str, str], ...]
    preserves: str

    @property
    def file(self) -> str:
        return f"src/click/{self.module}.py"

    @property
    def target(self) -> str:
        return f"{self.file}#{self.symbol}"


FEATURES = (
    ClickFeature(
        "click-iso8601", "types", "DateTime", "data-model",
        "Accept ISO 8601 date-times on demand",
        "A CLI that receives timestamps from other tools needs to accept offsets and fractional seconds.",
        "click.DateTime(formats=None, *, allow_iso8601=False)", "allow_iso8601",
        (
            ("ISO parsing enabled", "A timestamp has a numeric UTC offset",
             "The converted datetime retains the offset and fractional seconds."),
            ("A custom date format and ISO parsing are enabled", "A custom-format date or Z-suffixed timestamp is converted",
             "The configured format remains usable and the ISO timestamp resolves to UTC."),
        ),
        "Configured formats are tried first. When enabled, accept values supported by datetime.fromisoformat plus an uppercase Z suffix. Invalid values use the existing error behavior. When disabled, preserve current formats and errors.",
    ),
    ClickFeature(
        "click-prefix-help", "core", "Group", "api",
        "Group CLI help by command prefix",
        "A CLI with many commands needs help sections that reflect the workflows encoded in command names.",
        "click.Group(..., help_group_by_prefix=False)", "help_group_by_prefix",
        (
            ("Prefix grouping is enabled and visible commands contain hyphens", "The user requests help",
             "The first name segment determines a Commands (prefix) section and the full names stay visible."),
            ("The group contains unprefixed and hidden commands", "The user requests help and invokes a prefixed command",
             "Unprefixed commands retain a Commands section, hidden commands stay out of help and dispatch is unchanged."),
        ),
        "Sections follow first occurrence in sorted command order. Names with an empty segment before or after the first hyphen remain in Commands. Without grouping, preserve the existing help and visibility behavior.",
    ),
    ClickFeature(
        "click-confirm-budget", "termui", "confirm", "workflow",
        "Limit invalid confirmation answers",
        "A command that prompts for confirmation needs a bounded retry budget in scripted interactions.",
        "click.confirm(..., *, max_attempts=None)", "max_attempts",
        (
            ("A positive maximum is supplied", "Invalid answers exhaust the budget",
             "Print the existing invalid-input message and raise click.Abort before reading another answer."),
            ("A positive maximum is supplied", "A valid answer is entered within the budget",
             "Resolve the confirmation using the existing yes, no, default and abort semantics."),
        ),
        "The budget counts invalid answers. None keeps the existing unbounded retry behavior. Zero and negative values raise ValueError before prompting.",
    ),
    ClickFeature(
        "click-parameter-sources", "core", "Context.get_parameter_source", "cross-module",
        "Inspect parameter provenance in a single call",
        "CLI diagnostics need to report where parsed parameters came from without probing each parameter individually.",
        "click.Context.get_parameter_sources(*, source=None)", "get_parameter_sources",
        (
            ("Command-line and default sources were recorded", "The caller requests all sources",
             "Return a dictionary of the recorded names and their ParameterSource values."),
            ("Several source types were recorded", "The caller filters by source or modifies a returned dictionary",
             "Return only entries from the selected source and keep the Context state independent of the returned dictionary."),
        ),
        "The existing singular lookup and parameter parsing remain unchanged.",
    ),
    ClickFeature(
        "click-echo-terminator", "utils", "echo", "integration",
        "Use a configurable echo terminator",
        "CLI tools that write delimited records need echo to keep its stream behavior while writing a custom suffix.",
        "click.echo(..., *, end=None)", "end: str | bytes",
        (
            ("A string message and text terminator are provided", "echo writes to a text stream",
             "Append the chosen terminator instead of a newline."),
            ("A bytes message is sent to a binary stream", "echo is called with an explicit terminator or nl=False",
             "Append the bytes terminator when enabled and suppress it when nl=False."),
        ),
        "With end=None, retain the current newline, ANSI handling and flush behavior. Match the terminator to the message type using UTF-8. Invalid UTF-8 byte terminators for text messages raise UnicodeDecodeError.",
    ),
)
