"""Reads config.toml and the environment, and checks both."""

import os
import tomllib
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

from dotenv import load_dotenv

from .labels import LABELS

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = ("quote", "note", "todo", "money", "inspiration", "review")
MAX_TODOS = 40

DEFAULTS = {
    "language": "en",
    "timezone": "UTC",
    "title": "",
    "sections": ["quote", ["note", "todo"], "money", "review"],
    "todos": [],
    "carry_unfinished": True,
    "quotes_file": "",
    "inspiration": [],
    "budget": False,
    "columns": {"date": "", "budget": ""},
}


class BotError(Exception):
    """A problem the user can fix. The message says how."""


@dataclass
class Config:
    labels: dict
    zone: ZoneInfo
    title: str
    rows: list  # each row is a list of one or more section names
    todos: list
    carry_unfinished: bool
    quotes: list  # (text, author)
    inspiration: list
    budget: bool
    columns: dict

    def today(self) -> date:
        return datetime.now(self.zone).date()

    def page_title(self, day: date) -> str:
        try:
            return self.title.format(
                weekday=self.labels["weekdays"][day.weekday()],
                month=self.labels["months"][day.month - 1],
                day=day.day, year=day.year,
                dd=f"{day:%d}", mm=f"{day:%m}", yy=f"{day:%y}",
            )
        except (KeyError, IndexError, ValueError, AttributeError, TypeError) as error:
            raise BotError(
                "config.toml: title has a part I do not know. Use only {weekday} {day} "
                "{month} {year} {dd} {mm} {yy}."
            ) from error


def load_config(root: Path = ROOT) -> Config:
    path = root / "config.toml"
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise BotError(f"config.toml is missing from {root}.") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise BotError(f"config.toml cannot be read: {error}") from error

    _check(raw, DEFAULTS, "")
    values = {**DEFAULTS, **raw}
    columns = {**DEFAULTS["columns"], **values["columns"]}

    if values["language"] not in LABELS:
        raise BotError(f'config.toml: language must be one of {", ".join(LABELS)}.')
    labels = LABELS[values["language"]]

    zone = find_zone(values["timezone"])
    if not zone:
        raise BotError(f'config.toml: "{values["timezone"]}" is not a timezone. Use a name such as "Europe/Berlin".')

    rows = [row if isinstance(row, list) else [row] for row in values["sections"]]
    names = [name for row in rows for name in row]
    for name in names:
        if name not in SECTIONS:
            raise BotError(f'config.toml: unknown section "{name}". Use {", ".join(SECTIONS)}.')
    if len(names) != len(set(names)):
        raise BotError("config.toml: a section is listed twice.")

    for key in ("todos", "inspiration"):
        if not all(isinstance(line, str) and 0 < len(line.strip()) <= 2000 for line in values[key]):
            raise BotError(f"config.toml: {key} must be a list of texts, each up to 2000 characters.")
    if len(values["todos"]) > MAX_TODOS:
        raise BotError(f"config.toml: todos can have at most {MAX_TODOS} lines.")
    if "inspiration" in names and not values["inspiration"]:
        raise BotError('config.toml: add your own lines to inspiration, or remove it from sections.')

    quotes = []
    if "quote" in names:
        quotes = load_quotes(root / (values["quotes_file"] or f'quotes/{values["language"]}.txt'))

    config = Config(
        labels=labels, zone=zone, title=values["title"] or labels["title"],
        rows=[row for row in rows if row], todos=values["todos"],
        carry_unfinished=values["carry_unfinished"], quotes=quotes,
        inspiration=values["inspiration"], budget=values["budget"], columns=columns,
    )
    config.page_title(date(2026, 1, 1))  # find a bad title now, not tomorrow morning
    return config


def find_zone(name: str) -> ZoneInfo | None:
    """Windows opens "europe/berlin" too, GitHub and Linux do not. So look up the official spelling."""
    official = {zone.casefold(): zone for zone in available_timezones()}.get(name.strip().casefold())
    return ZoneInfo(official) if official else None


def _check(raw: dict, defaults: dict, prefix: str) -> None:
    for key, value in raw.items():
        if key not in defaults:
            raise BotError(f'config.toml: unknown setting "{prefix}{key}". Is it a typing mistake?')
        if type(value) is not type(defaults[key]):
            kinds = {str: "a text in quotes", bool: "true or false", list: "a list in [ ]", dict: "a table"}
            raise BotError(f"config.toml: {prefix}{key} must be {kinds[type(defaults[key])]}.")
        if isinstance(value, dict):
            _check(value, defaults[key], f"{key}.")


def load_quotes(path: Path) -> list:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise BotError(f"The quotes file cannot be read: {path.name}. Save it as UTF-8 text.") from error
    quotes = []
    for line in lines:
        text, _, author = line.partition("|")
        if text.strip() and not line.startswith("#"):
            quotes.append((text.strip()[:1900], author.strip()[:1900]))
    if not quotes:
        raise BotError(f"The quotes file is empty: {path.name}.")
    return quotes


def load_env(root: Path = ROOT) -> None:
    """Read .env. Values that are already in the environment win."""
    load_dotenv(root / ".env")


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


def need_env(name: str) -> str:
    value = env(name)
    if not value:
        raise BotError(
            f"{name} is not set. On your computer run: python -m scrumbot setup\n"
            f"On GitHub add {name} under Settings, Secrets and variables, Actions."
        )
    return value
