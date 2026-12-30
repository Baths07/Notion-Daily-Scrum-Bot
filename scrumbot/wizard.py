"""Setup and doctor."""

import getpass
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import set_key

from .config import ROOT, BotError, env, find_zone, load_config, need_env
from .labels import LABELS
from .notion import Notion, column, on

ID = re.compile(r"([0-9a-f]{32})$")


def page_id(pasted: str) -> str:
    """The 32 character ID inside a Notion link, or the ID itself."""
    link = urlparse(pasted.strip().strip("\"'<>"))
    opened = parse_qs(link.query).get("p", [""])[0]  # a page opened on top of another one
    for candidate in (opened, link.path.rstrip("/").rsplit("/", 1)[-1]):
        match = ID.search(candidate.lower().replace("-", ""))
        if match:
            return match[1]
    raise BotError("I cannot find a page ID in that. In Notion open the page, press Share, Copy link, and paste it.")


def ask(question: str, default: str = "") -> str:
    answer = input(f"{question} [{default}]: " if default else f"{question}: ").strip()
    return answer or default


def yes(question: str) -> bool:
    return ask(f"{question} (y/n)", "y").lower().startswith("y")


def save(root: Path, name: str, value: str) -> None:
    path = root / ".env"
    if not path.exists():
        path.touch(mode=0o600)
    set_key(path, name, value, quote_mode="never", encoding="utf-8")


def replace_line(path: Path, pattern: str, line: str) -> None:
    """Change one line of a text file and leave the rest, comments included."""
    old = path.read_bytes().decode("utf-8")
    new, count = re.subn(pattern, lambda match: match[1] + line, old, count=1, flags=re.MULTILINE)
    if not count:
        raise BotError(f"I could not change {path.name}. Edit it by hand: {line}")
    path.write_bytes(new.encode("utf-8"))


def choose_settings(root: Path) -> None:
    now = load_config(root)
    language = ask("Language of the page, en or tr", next(k for k in LABELS if LABELS[k] is now.labels)).lower()
    if language not in LABELS:
        raise BotError("The language must be en or tr.")
    answer = ask("Your timezone, for example Europe/Berlin", now.zone.key)
    zone = find_zone(answer)
    if not zone:
        raise BotError(f'"{answer}" is not a timezone. Use Region/City, for example America/New_York.')
    if LABELS[language] is not now.labels:
        replace_line(root / "config.toml", r'^(language = )"[^"\r\n]*"', f'"{language}"')
    if zone.key != now.zone.key:
        replace_line(root / "config.toml", r'^(timezone = )"[^"\r\n]*"', f'"{zone.key}"')
    workflow = root / ".github/workflows/daily.yml"
    if workflow.exists():
        try:
            replace_line(workflow, r'^( *timezone: )"[^"\r\n]*"', f'"{zone.key}"')
        except BotError:
            print(f'daily.yml has no timezone line to change. GitHub will not use "{zone.key}" for its schedule.')


def setup(root: Path = ROOT, connect=Notion) -> None:
    print("This connects the bot to your Notion. Step 3 of the README shows where the two answers are.\n")
    choose_settings(root)
    config = load_config(root)

    token = env("NOTION_TOKEN")
    if not (token and yes("A token is already saved. Use it?")):
        token = getpass.getpass("Notion token (it stays invisible while you paste): ").strip()
    if not token:
        raise BotError("No token was given.")
    if not re.fullmatch(r"[!-~]+", token):  # some Windows consoles type Ctrl+V as a character
        raise BotError("The token has characters that do not belong there. Copy it again and paste with a right click.")
    notion = connect(token)

    database_id = env("DATABASE_ID")
    if database_id and yes("A database is already connected. Keep it?"):
        source = notion.source(database_id, "the daily database")
        save(root, "NOTION_TOKEN", token)
        print("The saved database works.")
    else:
        parent = page_id(ask("Link of the Notion page that will hold the database"))
        notion.page(parent)
        save(root, "NOTION_TOKEN", token)
        save(root, "PARENT_PAGE_ID", parent)
        print("Notion accepted the token and the page.")
        database_id = find_database(notion, parent, config.labels["database"])
        if not database_id:
            database_id = notion.create_database(parent, config)
            print(f'Made the database "{config.labels["database"]}".')
        save(root, "DATABASE_ID", database_id)
        source = notion.source(database_id, "the daily database")

    column(source, "date", config.columns["date"])
    if config.budget:
        try:
            column(source, "number", config.columns["budget"])
        except BotError:
            name = config.columns["budget"] or config.labels["budget"]
            if not yes(f'Add a number column "{name}" to the database? Nothing else changes'):
                raise
            notion.add_number_column(source, name)

    print("\nReady. Make the first page:\n  python -m scrumbot run\n")
    print("To let GitHub do it every day, add these repository secrets")
    print("(Settings, Secrets and variables, Actions, New repository secret):")
    print("  NOTION_TOKEN        the token you just pasted")
    print(f"  DATABASE_ID         {database_id}")
    if config.budget and env("WEEKLY_DATABASE_ID"):
        print(f'  WEEKLY_DATABASE_ID  {env("WEEKLY_DATABASE_ID")}')


def find_database(notion: Notion, parent: str, title: str) -> str:
    """A database with our title that is already on the page, if the user wants it."""
    for item in notion.children(parent):
        if item["type"] == "child_database" and item["child_database"]["title"] == title:
            if yes(f'The page already has a database called "{title}". Use it?'):
                return item["id"]
    return ""


def doctor(root: Path = ROOT, connect=Notion) -> None:
    """Checks everything and changes nothing."""
    config = load_config(root)
    today = config.today()
    print(f"ok  config.toml. Today is {today} in {config.zone.key}. Title: {config.page_title(today)}")

    notion = connect(need_env("NOTION_TOKEN"))
    check_database(notion, config, need_env("DATABASE_ID"), "the daily database", config.budget)
    if config.budget and env("WEEKLY_DATABASE_ID"):
        check_database(notion, config, env("WEEKLY_DATABASE_ID"), "the budget database", True)
    print("\nReading works. Only a real run shows if the connection may also add pages.")


def check_database(notion: Notion, config, database_id: str, what: str, budget: bool) -> None:
    source = notion.source(database_id, what)
    print(f"ok  Notion opens {what}. Columns: " +
          ", ".join(f'{name} ({value["type"]})' for name, value in source["properties"].items()))
    date_column = column(source, "date", config.columns["date"])
    print(f'ok  date column: "{date_column}"')
    if budget:
        print(f'ok  budget column: "{column(source, "number", config.columns["budget"])}"')
    row = notion.find(source["id"], what, [on(date_column, "equals", config.today())], date_column)
    print(f'ok  {what} {"already has" if row else "does not have"} an entry for today')
