"""Commands: setup, doctor, run."""

import argparse
import sys

from .config import BotError, env, load_config, load_env, need_env
from .notion import Notion, run
from .page import as_text, build_page
from .wizard import doctor, setup


def make_page(dry_run: bool) -> None:
    config = load_config()
    if dry_run:
        today = config.today()
        print(config.page_title(today) + "\n")
        print(as_text(build_page(config, today)))
        print("\nThis is a preview. Nothing was sent.")
        if config.carry_unfinished:
            print("Unfinished to-dos from your last page will be added to the list.")
        if config.budget:
            print("The budget number from your last page will be copied into its column.")
        return

    result = run(Notion(need_env("NOTION_TOKEN")), config, need_env("DATABASE_ID"), env("WEEKLY_DATABASE_ID"))
    if result["created"]:
        print(f'Made the page for {config.today()}. Unfinished to-dos copied: {result["carried"]}.')
    else:
        print(f"There is already a page for {config.today()}. Nothing was changed.")
    if result["left"]:
        print(f'{result["left"]} more unfinished to-dos did not fit. They are still on your last page.')
    if not env("GITHUB_ACTIONS"):  # logs of a public repository are public
        print(result["url"])


def main(arguments: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles are not always UTF-8
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(prog="python -m scrumbot", description="A daily page for your own Notion.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="connect your Notion, step by step")
    commands.add_parser("doctor", help="check the connection, change nothing")
    commands.add_parser("run", help="make today's page if there is none").add_argument(
        "--dry-run", action="store_true", help="print the page here, without Notion")
    choice = parser.parse_args(arguments)

    try:
        load_env()
        if choice.command == "setup":
            setup()
        elif choice.command == "doctor":
            doctor()
        else:
            make_page(choice.dry_run)
    except BotError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
