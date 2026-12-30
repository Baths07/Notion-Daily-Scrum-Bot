import contextlib
import copy
import io
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrumbot import __main__ as cli
from scrumbot.config import MAX_TODOS, ROOT, BotError, load_config
from scrumbot.notion import run
from scrumbot.page import as_text, block, build_page, plain, text, todo
from scrumbot.wizard import doctor, page_id, setup
from tests.fake_notion import PARENT, TOKEN, FakeNotion

DAY = date(2026, 3, 2)


def day(value):
    return {"date": {"start": value.isoformat()}}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copy(ROOT / "config.toml", self.root)
        shutil.copytree(ROOT / "quotes", self.root / "quotes")
        (self.root / ".github/workflows").mkdir(parents=True)
        shutil.copy(ROOT / ".github/workflows/daily.yml", self.root / ".github/workflows")
        # The tests must not depend on how this copy of config.toml was edited.
        (self.root / "config.toml").write_text('language = "en"\ntimezone = "UTC"\n', encoding="utf-8")
        clean = {key: value for key, value in os.environ.items()
                 if key not in ("NOTION_TOKEN", "DATABASE_ID", "WEEKLY_DATABASE_ID", "PARENT_PAGE_ID", "GITHUB_ACTIONS")}
        patch = mock.patch.dict(os.environ, clean, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.fake = FakeNotion()

    def config(self, extra="", today=DAY):
        (self.root / "config.toml").write_text(extra, encoding="utf-8")
        config = load_config(self.root)
        config.today = lambda: today
        return config

    def run_bot(self, config, database, budget=""):
        return run(self.fake.connect(), config, database, budget)


class RunTest(Case):
    def setUp(self):
        super().setUp()
        self.database = self.fake.add_database("Daily", Name="title", Date="date", Mood="select")
        self.rows = self.fake.databases[self.database]["rows"]

    def test_second_run_changes_nothing(self):
        config = self.config()
        self.assertTrue(self.run_bot(config, self.database)["created"])
        self.rows[0]["properties"]["Name"] = "typed by the user"
        before = copy.deepcopy((self.fake.databases, self.fake.blocks))
        self.fake.requests.clear()
        self.assertFalse(self.run_bot(config, self.database)["created"])
        self.assertEqual(before, (self.fake.databases, self.fake.blocks))
        self.assertTrue(all(method == "GET" or path.endswith("/query") for method, path, _ in self.fake.requests))

    def test_unknown_columns_stay(self):
        self.run_bot(self.config(), self.database)
        self.assertEqual(self.fake.databases[self.database]["columns"],
                         {"Name": "title", "Date": "date", "Mood": "select"})

    def test_carries_unfinished_todos_and_leaves_old_page(self):
        done = todo([text("done")])
        done["to_do"]["checked"] = True
        columns = [{"type": "column", "column": {"children": blocks}} for blocks in (
            [block("paragraph", text("note"))],
            [todo([text("Call Ada")]), done, todo([]), todo([text("Water plants")]), todo([text("call ada")])])]
        old = self.fake.add_row(self.database, [{"type": "column_list", "column_list": {"children": columns}}],
                                Date=day(DAY - timedelta(days=3)))
        before = copy.deepcopy(self.fake.blocks[old["id"]])
        result = self.run_bot(self.config('todos = ["Water plants"]'), self.database)
        self.assertEqual(result["carried"], 1)
        shown = [plain(item["to_do"]["rich_text"]) for item in self.all_blocks() if item["type"] == "to_do"]
        self.assertEqual(shown, ["Water plants", "Call Ada"])
        self.assertEqual(before, self.fake.blocks[old["id"]])

    def all_blocks(self):
        children = self.fake.requests[-1][2]["children"]
        for item in children:
            if item["type"] == "column_list":
                for column in item["column_list"]["children"]:
                    yield from column["column"]["children"]
            else:
                yield item

    def test_carry_off_old_and_too_many(self):
        self.fake.add_row(self.database, [todo([text("x")])], Date=day(DAY - timedelta(days=8)))
        self.assertEqual(self.run_bot(self.config(), self.database)["carried"], 0)
        self.fake.store(self.rows[-1]["id"], [todo([text(f"task {n}")]) for n in range(MAX_TODOS + 5)])
        tomorrow = DAY + timedelta(days=1)
        result = self.run_bot(self.config("carry_unfinished = false", tomorrow), self.database)
        self.assertEqual(result["carried"], 0)
        self.rows.pop()
        result = self.run_bot(self.config("", tomorrow), self.database)
        self.assertEqual((result["carried"], result["left"]), (MAX_TODOS, 5))

    def test_budget_on_daily_pages(self):
        self.fake.databases[self.database]["columns"]["Total budget"] = "number"
        config = self.config("budget = true")
        self.run_bot(config, self.database)
        self.assertNotIn("Total budget", self.rows[0]["properties"])  # nothing to carry yet
        self.rows[0]["properties"]["Total budget"] = {"number": 120.5}
        self.run_bot(config, self.database)
        self.assertEqual(self.rows[0]["properties"]["Total budget"], {"number": 120.5})
        config.today = lambda: DAY + timedelta(days=2)
        self.run_bot(config, self.database)
        self.assertEqual(self.rows[1]["properties"]["Total budget"], {"number": 120.5})

    def test_zero_is_a_budget(self):
        self.fake.databases[self.database]["columns"]["Total budget"] = "number"
        self.fake.add_row(self.database, Date=day(DAY - timedelta(days=1)), **{"Total budget": {"number": 0}})
        self.run_bot(self.config("budget = true"), self.database)
        self.assertEqual(self.rows[-1]["properties"]["Total budget"], {"number": 0})

    def test_older_setup_with_budget_database(self):
        self.fake.databases[self.database]["columns"]["Toplam Bütçe"] = "number"
        weekly = self.fake.add_database("Weekly", **{"Name": "title", "Date": "date", "Toplam Bütçe": "number"})
        rows = self.fake.databases[weekly]["rows"]
        self.fake.add_row(weekly, Date=day(DAY - timedelta(days=1)), **{"Toplam Bütçe": {"number": 40}})
        config = self.config('budget = true\nlanguage = "tr"')
        self.run_bot(config, self.database, weekly)
        self.assertEqual(rows[1]["properties"]["Toplam Bütçe"], {"number": 40})
        self.assertEqual(self.rows[0]["properties"]["Toplam Bütçe"], {"number": 40})
        rows[1]["properties"]["Toplam Bütçe"] = {"number": 35}
        self.rows.clear()  # as if adding the page had failed
        self.run_bot(config, self.database, weekly)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["properties"]["Toplam Bütçe"], {"number": 35})
        self.assertEqual(self.rows[0]["properties"]["Toplam Bütçe"], {"number": 35})

    def test_other_column_names(self):
        other = self.fake.add_database("Mine", Entry="title", When="date", Due="date")
        with self.assertRaisesRegex(BotError, "columns"):
            self.run_bot(self.config(), other)
        with self.assertRaisesRegex(BotError, 'called "Nope"'):
            self.run_bot(self.config('[columns]\ndate = "Nope"'), other)
        self.assertTrue(self.run_bot(self.config('[columns]\ndate = "When"'), other)["created"])

    def test_errors_are_sentences(self):
        for status, code, words in [
            (401, "unauthorized", "token"), (403, "restricted_resource", "capabilities"),
            (404, "object_not_found", "Connections"), (400, "validation_error", "refused"),
            (409, "conflict_error", "later"), (529, "service_overload", "later"),
        ]:
            with self.subTest(status):
                self.fake.fail = (status, code)
                with self.assertRaisesRegex(BotError, words):
                    self.run_bot(self.config(), self.database)


class PageTest(Case):
    def test_every_section_fits_the_limits(self):
        for sections in ('["quote", "note", "todo", "money", "inspiration", "review"]',
                         '[["quote", "note", "todo", "money", "inspiration", "review"]]'):
            for language in ("en", "tr"):
                config = self.config(f'language = "{language}"\nsections = {sections}\ninspiration = ["Go on."]\n'
                                     f"todos = {['x'] * MAX_TODOS}")
                blocks = build_page(config, DAY, [[text(str(n))] for n in range(MAX_TODOS)])
                self.fake.check_blocks(blocks, 0)
                self.assertIn("Go on.", as_text(blocks))

    def test_titles(self):
        self.assertEqual(self.config().page_title(DAY), "Monday, 2 March 2026")
        self.assertEqual(self.config('language = "tr"').page_title(DAY), "2 Mart 2026, Pazartesi")
        self.assertEqual(self.config('title = "{dd}.{mm}.{yy} Notes"').page_title(DAY), "02.03.26 Notes")

    def test_quote_changes_every_day_only(self):
        config = self.config('sections = ["quote"]')
        self.assertEqual(build_page(config, DAY), build_page(config, DAY))
        self.assertNotEqual(build_page(config, DAY), build_page(config, DAY + timedelta(days=1)))

    def test_bad_config(self):
        for content, words in [
            ("langage = 1", "typing mistake"), ('language = "de"', "language"), ('timezone = "Mars"', "timezone"),
            ('sections = ["notes"]', "unknown section"), ('sections = ["note", "note"]', "twice"),
            ('budget = "yes"', "true or false"), ('title = "{foo}"', "title"), ("a = = 1", "cannot be read"),
            ('sections = ["inspiration"]', "inspiration"), ('quotes_file = "none.txt"', "quotes file"),
            ("[columns]\nday = 'x'", "columns.day"), ("todos = [1]", "todos"),
        ]:
            with self.subTest(content), self.assertRaisesRegex(BotError, words):
                self.config(content)

    def test_shipped_config_is_valid(self):
        load_config(ROOT)


class SetupTest(Case):
    def answers(self, *answers, token=TOKEN):
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=answers), mock.patch("getpass.getpass", return_value=token), \
                contextlib.redirect_stdout(out):
            setup(self.root, self.fake.connect)
        return out.getvalue()

    def saved(self):
        return dict(line.split("=", 1) for line in (self.root / ".env").read_text().splitlines())

    def test_first_setup(self):
        output = self.answers("tr", "Europe/Istanbul", f"https://www.notion.so/My-page-{PARENT}?pvs=4")
        database, made = next(iter(self.fake.databases.items()))
        self.assertEqual(made["columns"], {"Ad": "title", "Tarih": "date"})
        self.assertEqual(self.saved(), {"NOTION_TOKEN": TOKEN, "PARENT_PAGE_ID": PARENT, "DATABASE_ID": database})
        self.assertNotIn(TOKEN, output)
        self.assertIn(database, output)
        self.assertIn('timezone: "Europe/Istanbul"', (self.root / ".github/workflows/daily.yml").read_text())
        self.assertEqual(load_config(self.root).zone.key, "Europe/Istanbul")

        # The .env file is lost: the same database is offered, not a second one.
        (self.root / ".env").unlink()
        self.answers("", "", PARENT, "y")
        self.assertEqual(len(self.fake.databases), 1)
        self.assertEqual(self.saved()["DATABASE_ID"], database)

    def test_adds_only_the_budget_column(self):
        database = self.fake.add_database("Daily notes", Name="title", Date="date", Mood="select")
        os.environ.update(NOTION_TOKEN=TOKEN, DATABASE_ID=database)
        self.config("budget = true")
        self.answers("", "", "y", "y", "y")
        self.assertEqual(self.fake.databases[database]["columns"],
                         {"Name": "title", "Date": "date", "Mood": "select", "Total budget": "number"})

    def test_own_database_is_asked_for_settings_too(self):
        database = self.fake.add_database("Mine", Name="title", Date="date")
        os.environ["DATABASE_ID"] = database
        self.answers("tr", "europe/istanbul", "y")
        self.assertEqual(load_config(self.root).labels["date"], "Tarih")
        for name in ("config.toml", ".github/workflows/daily.yml"):
            self.assertIn('"Europe/Istanbul"', (self.root / name).read_text(encoding="utf-8"))
        self.assertEqual(len(self.fake.databases), 1)

    def test_token_with_a_control_character(self):
        with self.assertRaisesRegex(BotError, "right click"):
            self.answers("", "", token="\x16")

    def test_wrong_token_saves_nothing(self):
        with self.assertRaisesRegex(BotError, "token"):
            self.answers("en", "UTC", PARENT, token="wrong")
        self.assertFalse((self.root / ".env").exists())

    def test_page_links(self):
        dashed = "12345678-1234-1234-1234-1234567890ab"
        wanted = dashed.replace("-", "")
        for link in (wanted, dashed, f"https://www.notion.so/team/Cafe-{wanted}?pvs=4", f"https://app.notion.com/p/{wanted}",
                     f"https://www.notion.so/team/{'b' * 32}?v={'c' * 32}&p={wanted}", f" https://notion.so/{dashed}/ "):
            self.assertEqual(page_id(link), wanted)
        with self.assertRaises(BotError):
            page_id("https://www.notion.so/team/My-page")

    def test_doctor_only_reads(self):
        database = self.fake.add_database("Daily", Name="title", Date="date")
        os.environ.update(NOTION_TOKEN=TOKEN, DATABASE_ID=database)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            doctor(self.root, self.fake.connect)
        self.assertIn('date column: "Date"', out.getvalue())
        self.assertTrue(all(method == "GET" or path.endswith("/query") for method, path, _ in self.fake.requests))


class CommandTest(Case):
    def command(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "load_env"), mock.patch.object(cli, "load_config", lambda: load_config(self.root)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(arguments))
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_uses_no_network(self):
        with mock.patch.object(cli, "Notion", side_effect=AssertionError("network")):
            code, out, _ = self.command("run", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("## To do", out)

    def test_missing_secret_is_an_error(self):
        code, _, err = self.command("run")
        self.assertEqual(code, 1)
        self.assertIn("NOTION_TOKEN is not set", err)

    def test_public_log_has_no_link(self):
        database = self.fake.add_database("Daily", Name="title", Date="date")
        os.environ.update(NOTION_TOKEN=TOKEN, DATABASE_ID=database)
        with mock.patch.object(cli, "Notion", self.fake.connect):
            self.assertIn("https://", self.command("run")[1])
            os.environ["GITHUB_ACTIONS"] = "true"
            self.assertNotIn("https://", self.command("run")[1])
            self.fake.fail = (404, "object_not_found")
            self.assertEqual(self.command("run")[0], 1)


if __name__ == "__main__":
    unittest.main()
