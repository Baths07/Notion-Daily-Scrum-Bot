"""Builds the daily page. No network here."""

from datetime import date

from .config import Config


def text(content: str, **style) -> dict:
    part = {"type": "text", "text": {"content": content}}
    return {**part, "annotations": style} if style else part


def block(kind: str, *parts: dict, **extra) -> dict:
    return {"object": "block", "type": kind, kind: {"rich_text": list(parts), **extra}}


def todo(parts: list) -> dict:
    return block("to_do", *parts, checked=False)


def callout(content: str) -> dict:
    icon = {"type": "icon", "icon": {"name": "star", "color": "gray"}}
    return block("callout", text(content), icon=icon, color="gray_background")


def pick(items: list, day: date):
    """The same item all day, the next one tomorrow."""
    return items[day.toordinal() % len(items)]


def section(name: str, config: Config, day: date, carried: list) -> list:
    if name == "quote":
        quote, author = pick(config.quotes, day)
        parts = [text(quote)] + ([text(f"\n{author}", color="gray")] if author else [])
        return [block("quote", *parts)]

    heading = block("heading_3", text(config.labels[name]))
    if name == "todo":
        todos = [todo([text(line)]) for line in config.todos] + [todo(parts) for parts in carried]
        return [heading, *(todos or [todo([]) for _ in range(3)])]
    if name == "inspiration":
        return [heading, callout(pick(config.inspiration, day))]
    if name == "review":
        return [heading, callout(config.labels["review_question"]), block("paragraph")]
    return [heading, block("paragraph")]


def build_page(config: Config, day: date, carried: list = ()) -> list:
    """All blocks of the page. `carried` holds the rich text of unfinished to-dos."""
    blocks = []
    for row in config.rows:
        if blocks:
            blocks.append({"object": "block", "type": "divider", "divider": {}})
        parts = [section(name, config, day, list(carried)) for name in row]
        if len(parts) == 1:
            blocks += parts[0]
        else:
            columns = [{"object": "block", "type": "column", "column": {"children": part}} for part in parts]
            blocks.append({"object": "block", "type": "column_list", "column_list": {"children": columns}})
    return blocks


def plain(parts: list) -> str:
    return "".join(part.get("plain_text") or part.get("text", {}).get("content", "") for part in parts)


def as_text(blocks: list, indent: str = "") -> str:
    """The page as plain text, for --dry-run."""
    marks = {"heading_3": "## ", "to_do": "[ ] ", "quote": "> ", "callout": "| "}
    lines = []
    for item in blocks:
        kind = item["type"]
        body = item[kind]
        if kind == "divider":
            lines.append("-" * 40)
        elif kind == "column_list":
            for number, column in enumerate(body["children"], 1):
                lines.append(f"(column {number})")
                lines.append(as_text(column["column"]["children"], indent + "    "))
        else:
            lines += [indent + marks.get(kind, "") + line for line in plain(body["rich_text"]).split("\n")]
    return "\n".join(lines)
