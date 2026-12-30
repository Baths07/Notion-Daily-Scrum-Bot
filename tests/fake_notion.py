"""A small Notion in memory. It answers HTTP requests, so the real client library is tested too.

It refuses every request that would change or delete something that exists.
"""

import json
import re

import httpx

from scrumbot.notion import API_VERSION, Notion

PARENT = "a" * 32
TOKEN = "test-token"


class FakeNotion:
    def __init__(self):
        self.databases = {}  # id -> {"title", "columns": {name: type}, "rows": [page]}
        self.blocks = {PARENT: []}  # parent id -> child blocks
        self.pages = {PARENT}
        self.requests = []
        self.fail = None  # (status, code): answer everything with this error
        self.count = 0

    def connect(self, token=TOKEN):
        return Notion(token, httpx.Client(transport=httpx.MockTransport(self.answer)))

    def new_id(self):
        self.count += 1
        return f"{self.count:032x}"

    def add_database(self, title, **columns):
        new = self.new_id()
        self.databases[new] = {"title": title, "columns": columns, "rows": []}
        self.blocks[PARENT].append({"id": new, "type": "child_database", "child_database": {"title": title}})
        return new

    def add_row(self, database, blocks=(), **values):
        row = {"object": "page", "id": self.new_id(), "properties": values}
        row["url"] = f"https://notion.test/{row['id']}"
        self.databases[database]["rows"].append(row)
        self.store(row["id"], blocks)
        return row

    def store(self, parent, blocks):
        self.blocks[parent] = []
        for item in blocks:
            body = {key: value for key, value in item[item["type"]].items() if key != "children"}
            for part in body.get("rich_text", []):
                part["plain_text"] = part["text"]["content"]
            saved = {"id": self.new_id(), "type": item["type"], item["type"]: body}
            children = item[item["type"]].get("children", [])
            saved["has_children"] = bool(children)
            self.blocks[parent].append(saved)
            self.store(saved["id"], children)

    def answer(self, request):
        path = request.url.path.removeprefix("/v1/")
        body = json.loads(request.content) if request.content else {}
        self.requests.append((request.method, path, body))
        if self.fail:
            return self.error(*self.fail)
        assert request.headers["Notion-Version"] == API_VERSION
        if request.headers["Authorization"] != f"Bearer {TOKEN}":
            return self.error(401, "unauthorized")
        return self.route(request.method, path, body, request.url.params)

    def route(self, method, path, body, params):
        kind, _, rest = path.partition("/")
        item = rest.split("/")[0]
        if (method, path) == ("POST", "databases"):
            columns = body["initial_data_source"]["properties"]
            new = self.add_database(body["title"][0]["text"]["content"],
                                    **{name: next(iter(value)) for name, value in columns.items()})
            return self.ok({"id": new})
        if (method, path) == ("POST", "pages"):
            self.check_blocks(body.get("children", []), 0)
            database = body["parent"]["data_source_id"].removeprefix("source-")
            assert set(body["properties"]) <= set(self.databases[database]["columns"])
            return self.ok(self.add_row(database, body.get("children", []), **body["properties"]))
        if method == "GET" and kind == "pages" and item in self.pages:
            return self.ok({"id": item})
        if method == "GET" and re.fullmatch(r"blocks/\w+/children", path) and item in self.blocks:
            start = int(params.get("start_cursor", 0))
            found = self.blocks[item]  # two at a time, so that paging is always tested
            return self.ok({"results": found[start:start + 2], "has_more": start + 2 < len(found),
                            "next_cursor": str(start + 2)})
        if method == "GET" and kind == "databases" and item in self.databases:
            return self.ok({"id": item, "data_sources": [{"id": f"source-{item}", "name": "x"}]})
        source = self.databases.get(item.removeprefix("source-"))
        if kind == "data_sources" and source:
            if method == "POST" and path.endswith("/query"):
                return self.ok({"results": self.query(source, body), "has_more": False})
            if method == "PATCH":
                assert set(body) == {"properties"}
                for name, value in body["properties"].items():
                    assert value is not None and name not in source["columns"], "would destroy a column"
                    source["columns"][name] = next(iter(value))
            if method in ("GET", "PATCH"):
                return self.ok({"id": item, "properties": {
                    name: {"type": type_} for name, type_ in source["columns"].items()}})
        assert method == "GET", f"the bot must not send {method} {path}"
        return self.error(404, "object_not_found")

    @staticmethod
    def query(source, body):
        def matches(row, condition):
            name = condition["property"]
            assert name in source["columns"]
            value = row["properties"].get(name)
            if "number" in condition:
                return bool(value) and value["number"] is not None
            day = value["date"]["start"][:10] if value else ""
            tests = {"equals": lambda w: day == w, "before": lambda w: "" < day < w,
                     "on_or_after": lambda w: day >= w}
            return all(tests[test](wanted) for test, wanted in condition["date"].items())

        rows = [row for row in source["rows"] if all(matches(row, c) for c in body["filter"]["and"])]
        column = body["sorts"][0]["property"]
        rows.sort(key=lambda row: row["properties"][column]["date"]["start"], reverse=True)
        return rows[:body["page_size"]]

    def check_blocks(self, blocks, depth):
        """Limits from the Notion documentation."""
        assert len(blocks) <= 100
        assert depth <= 2 or not blocks, "more than two levels of children"
        for item in blocks:
            children = item[item["type"]].get("children", [])
            if item["type"] == "column_list":
                assert len(children) >= 2
            self.check_blocks(children, depth + 1)

    @staticmethod
    def ok(body):
        return httpx.Response(200, json=body)

    @staticmethod
    def error(status, code):
        return httpx.Response(status, json={"object": "error", "status": status, "code": code, "message": "no"})
