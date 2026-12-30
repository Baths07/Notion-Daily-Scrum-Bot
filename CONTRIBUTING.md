# Contributing

Bug reports and small fixes are welcome. For a bigger change, open an issue first.

```
python -m pip install -r requirements.txt
python -m unittest discover tests
```

The tests need no account and no network. `tests/fake_notion.py` answers in place of Notion.

Rules the code keeps:

- It only adds. The fake Notion fails a test if the bot changes or removes something that exists.
- A second run on the same day does nothing.
- An error is one clear sentence and exit code 1.
- Every word that goes into Notion is in `scrumbot/labels.py`. For a new language, add it there and add `quotes/<language>.txt`.
- Quotes must be in the public domain, with the right author. Check the source, not a quotes website.

The Notion API version is fixed in `scrumbot/notion.py`. It is the one that notion-client 3.1.0 is made for. Before you change it, read [Notion's upgrade guides](https://developers.notion.com/reference/versioning). From version 2026-12-01 a query returns only the title unless it asks for other properties, and the budget needs them.
