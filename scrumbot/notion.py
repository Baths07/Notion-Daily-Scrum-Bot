"""Everything that talks to Notion.

The bot reads, adds pages and, in setup only, adds a database or a column.
It has no code that changes or deletes an existing page, block or column.
"""

import logging
from datetime import date, timedelta

import httpx
from notion_client import Client
from notion_client.errors import HTTPResponseError, NotionClientErrorBase

from .config import MAX_TODOS, BotError, Config
from .labels import LABELS
from .page import build_page

API_VERSION = "2025-09-03"
LOOK_BACK_DAYS = 7
STYLES = ("bold", "italic", "strikethrough", "underline", "code", "color")


class Notion:
    def __init__(self, token: str, http: httpx.Client | None = None):
        self.api = Client(client=http, auth=token, notion_version=API_VERSION, log_level=logging.CRITICAL)

    def call(self, method, *args, what: str = "", **kwargs):
        """Call the API and turn every failure into a sentence the user can act on."""
        try:
            return method(*args, **kwargs)
        except HTTPResponseError as error:
            raise BotError(explain(error, what)) from error
        except (NotionClientErrorBase, httpx.HTTPError) as error:
            raise BotError(
                f"Could not reach Notion ({type(error).__name__}). Check the internet connection and "
                "run it again. A second run never makes a second page for the same day."
            ) from error

    # Reading

    def page(self, page_id: str) -> dict:
        return self.call(self.api.pages.retrieve, page_id, what="the parent page")

    def children(self, block_id: str):
        cursor = {}
        while True:
            result = self.call(self.api.blocks.children.list, block_id, what="the page", page_size=100, **cursor)
            yield from result["results"]
            if not result.get("has_more"):
                return
            cursor = {"start_cursor": result["next_cursor"]}

    def source(self, database_id: str, what: str) -> dict:
        """The data source (the table) inside a database, with its columns."""
        database = self.call(self.api.databases.retrieve, database_id, what=what)
        sources = database.get("data_sources") or []
        if database.get("in_trash") or not sources:
            raise BotError(f"{what} is in the trash, or is a linked view. Use the original database.")
        return self.call(self.api.data_sources.retrieve, sources[0]["id"], what=what)

    def find(self, source_id: str, what: str, conditions: list, date_column: str) -> dict | None:
        result = self.call(
            self.api.data_sources.query, source_id, what=what, page_size=1,
            filter={"and": conditions}, sorts=[{"property": date_column, "direction": "descending"}],
        )
        return next(iter(result["results"]), None)

    def unfinished(self, block_id: str) -> list:
        """Rich text of every unticked to-do on a page, also inside columns and toggles."""
        found = []
        for item in self.children(block_id):
            kind = item["type"]
            if kind == "to_do" and not item["to_do"]["checked"]:
                parts = copy_text(item["to_do"]["rich_text"])
                if "".join(part["text"]["content"] for part in parts).strip():
                    found.append(parts)
            if item.get("has_children") and kind not in ("child_page", "child_database", "synced_block"):
                found += self.unfinished(item["id"])
        return found

    # Adding

    def create_database(self, parent_id: str, config: Config) -> str:
        labels = config.labels
        columns = {labels["name"]: {"title": {}}, config.columns["date"] or labels["date"]: {"date": {}}}
        if config.budget:
            columns[config.columns["budget"] or labels["budget"]] = {"number": {"format": "number"}}
        created = self.call(
            self.api.databases.create, what="the parent page",
            parent={"type": "page_id", "page_id": parent_id},
            title=[{"type": "text", "text": {"content": labels["database"]}}],
            initial_data_source={"properties": columns},
        )
        return created["id"]

    def add_number_column(self, source: dict, name: str) -> None:
        if name in source["properties"]:
            raise BotError(f'The column "{name}" exists but is not a number column. Rename one of them.')
        self.call(self.api.data_sources.update, source["id"], what="the daily database",
                  properties={name: {"number": {"format": "number"}}})

    def add_page(self, source_id: str, what: str, properties: dict, children: list | None = None) -> dict:
        extra = {"children": children} if children else {}
        return self.call(self.api.pages.create, what=what, properties=properties,
                         parent={"type": "data_source_id", "data_source_id": source_id}, **extra)


def explain(error: HTTPResponseError, what: str) -> str:
    code = getattr(error.code, "value", error.code)
    if error.status == 401:
        return "Notion does not accept the token. Copy it again and run: python -m scrumbot setup"
    if error.status == 404:
        return (f"Notion cannot find {what}. Most often the connection has no access to it: open it in Notion, "
                "press the ... menu, Connections, and add your connection. Also check the ID.")
    if error.status == 403:
        return ("The connection is not allowed to do this. In the Notion developer portal give it the "
                "read, update and insert content capabilities.")
    if error.status == 429:
        return "Notion says there were too many requests. Wait a few minutes and run it again."
    if error.status >= 500 or error.status == 409:
        return f"Notion has a problem right now ({error.status}). Run it again later. It will not make a second page."
    return f"Notion refused the request for {what}: {error} ({code})"


def copy_text(parts: list) -> list:
    """Rich text as we may send it back: words, simple style and web links."""
    copied = []
    for part in parts[:100]:
        content = {"content": part.get("plain_text", "")[:2000]}
        link = part.get("href") or ""
        if link.startswith(("http://", "https://")):
            content["link"] = {"url": link}
        style = {key: value for key, value in part.get("annotations", {}).items() if key in STYLES}
        copied.append({"type": "text", "text": content, "annotations": style})
    return copied


def column(source: dict, kind: str, wanted: str = "") -> str:
    """Name of the title, date or number column to use."""
    names = [name for name, value in source["properties"].items() if value["type"] == kind]
    if kind == "title":
        return names[0]
    setting = "date" if kind == "date" else "budget"
    if wanted:
        if wanted in names:
            return wanted
        raise BotError(f'The database has no {kind} column called "{wanted}". Check [columns] in config.toml.')
    for labels in LABELS.values():
        if labels[setting] in names:
            return labels[setting]
    if kind == "date" and len(names) == 1:
        return names[0]
    raise BotError(
        f"I cannot tell which {kind} column of the database to use. Write its name under [columns] {setting} "
        "in config.toml" + (", or run setup to add one." if kind == "number" else ".")
    )


def run(notion: Notion, config: Config, database_id: str, budget_id: str = "") -> dict:
    """Make today's page if there is none. Returns what happened."""
    today = config.today()
    source = notion.source(database_id, "the daily database")
    date_column = column(source, "date", config.columns["date"])
    budget_column = column(source, "number", config.columns["budget"]) if config.budget else ""

    existing = notion.find(source["id"], "the daily database", [on(date_column, "equals", today)], date_column)
    if existing:
        return {"created": False, "url": existing.get("url", ""), "carried": 0, "left": 0}

    carried, left = [], 0
    if config.carry_unfinished and any("todo" in row for row in config.rows):
        last = notion.find(source["id"], "the daily database", [
            on(date_column, "before", today),
            on(date_column, "on_or_after", today - timedelta(days=LOOK_BACK_DAYS)),
        ], date_column)
        if last:
            carried, left = to_carry(notion.unfinished(last["id"]), config.todos)

    properties = {
        column(source, "title"): {"title": [{"type": "text", "text": {"content": config.page_title(today)}}]},
        date_column: {"date": {"start": today.isoformat()}},
    }
    if budget_column:
        if budget_id:
            number = budget_from_database(notion, config, budget_id, today)
        else:
            number = last_number(notion, source["id"], "the daily database", date_column, budget_column, today)
        if number is not None:
            properties[budget_column] = {"number": number}

    page = notion.add_page(source["id"], "the daily database", properties, build_page(config, today, carried))
    return {"created": True, "url": page.get("url", ""), "carried": len(carried), "left": left}


def on(date_column: str, test: str, day: date) -> dict:
    return {"property": date_column, "date": {test: day.isoformat()}}


def to_carry(found: list, starters: list) -> tuple[list, int]:
    """Drop repeats and to-dos that are on every page anyway. Returns (to-dos, how many did not fit)."""
    seen = {line.strip().casefold() for line in starters}
    unique = []
    for parts in found:
        words = "".join(part["text"]["content"] for part in parts).strip().casefold()
        if words not in seen:
            seen.add(words)
            unique.append(parts)
    return unique[:MAX_TODOS], max(0, len(unique) - MAX_TODOS)


def last_number(notion: Notion, source_id: str, what: str, date_column: str, number_column: str, today: date):
    """The number on the newest earlier page that has one."""
    row = notion.find(source_id, what, [
        on(date_column, "before", today),
        {"property": number_column, "number": {"is_not_empty": True}},
    ], date_column)
    return row["properties"][number_column]["number"] if row else None


def budget_from_database(notion: Notion, config: Config, budget_id: str, today: date):
    """Older setups keep the budget in a second database with one row per day."""
    what = "the budget database"
    source = notion.source(budget_id, what)
    date_column = column(source, "date", config.columns["date"])
    number_column = column(source, "number", config.columns["budget"])
    row = notion.find(source["id"], what, [on(date_column, "equals", today)], date_column)
    if row:
        return row["properties"][number_column]["number"]
    number = last_number(notion, source["id"], what, date_column, number_column, today)
    if number is not None:
        notion.add_page(source["id"], what, {
            date_column: {"date": {"start": today.isoformat()}}, number_column: {"number": number},
        })
    return number
