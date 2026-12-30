<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/banner-dark.png">
  <img src="images/banner-light.png" alt="Daily Scrum Bot. A fresh page every morning. An open notebook under a rising sun, drawn in tiny letters.">
</picture>

English | [Türkçe](README.tr.md)

This bot adds one page a day to your own Notion: a quote, notes, a to-do list, money notes and an end-of-day review. Unfinished to-dos from the last page come along, and if you like, so does a budget number.

It only adds. It never changes or deletes a page, a column or a word that is already there. If today's page exists, it does nothing.

> **New, and not yet run against a live Notion account in this version.** The tests use a stand-in for Notion, and what the bot sends was checked against the request format that Notion publishes. The GitHub schedule has not been run yet either. If something breaks, please open an issue.

![The daily page: title, date, budget, quote, notes next to to-dos, money notes, end of day](images/page.png)

*Illustration. It is drawn from the blocks the bot builds, and is not a screenshot of Notion. The to-dos and the number are made up.*

## Start

You need a Notion account and [Python](https://www.python.org/downloads/) 3.11 or newer. Plan about ten minutes.

**1. Get the files.** Press **Code**, **Download ZIP** and unpack it, or:

```
git clone https://github.com/Baths07/Notion-Daily-Scrum-Bot.git
cd Notion-Daily-Scrum-Bot
```

Open a terminal in that folder and install what it needs:

```
python -m pip install -r requirements.txt
```

To see the page before you connect anything: `python -m scrumbot run --dry-run`

**2. Make a connection in Notion.** You must be an owner of the workspace. In your own personal workspace you are.

1. Open [app.notion.com/developers/connections](https://app.notion.com/developers/connections) and press **New connection**.
2. Give it a name, choose **API token** and create it.
3. On the **Configuration** tab, allow it to read, update and insert content. Copy the token.

**3. Give it one page.** Make an empty page in Notion, for example "Journal". Open its **•••** menu, **Connections**, **Add connection**, and pick yours. The connection sees this page and what is inside it, and nothing else. Then press **Share**, **Copy link**.

**4. Run setup.** It asks for your language, your timezone, the token and the link. The token stays invisible while you paste it.

```
python -m scrumbot setup
```

It makes a database called "Daily notes" on your page and saves the answers in a file called `.env`. That file holds your token, so do not share it.

**5. Make the first page.**

```
python -m scrumbot run
```

You can stop here and run that line each morning. To have it done for you, go on.

## Every day by itself, with GitHub

**6. Put your copy in a private repository.** Make a new, empty, private repository on GitHub. Then, in the folder you cloned:

```
git remote set-url origin https://github.com/YOUR-NAME/YOUR-REPOSITORY.git
git add config.toml .github/workflows/daily.yml
git commit -m "My settings"
git push -u origin main
```

If you downloaded the ZIP, clone with git first and copy your `.env`, `config.toml` and `.github/workflows/daily.yml` into the new folder.

Private is better, because `config.toml` can hold your own to-dos. A fork of a public repository is always public, and GitHub does not start schedules in a fork until you enable them on its **Actions** tab.

**7. Add the secrets.** In your repository open **Settings**, **Secrets and variables**, **Actions**, **New repository secret**. Setup printed the values to use.

| Name | Value |
|---|---|
| `NOTION_TOKEN` | the token from step 2 |
| `DATABASE_ID` | the ID that setup printed. It is also in `.env` |

**8. Try it.** Open **Actions**, **daily page**, **Run workflow**. If you already have a page for today, the log says so and nothing changes.

**When does it run?** Around 05:17 in your timezone. Setup wrote the timezone into `.github/workflows/daily.yml`; without that line GitHub counts in UTC. To change the hour, edit `cron: "17 5 * * *"`: first the minute, then the hour. GitHub may start late when it is busy, and can skip a run. A missed day is not filled in later.

**It can switch itself off.** In a public repository GitHub disables schedules after 60 days without activity. Open **Actions**, **daily page**, **Enable workflow** to turn it on again.

Without secrets the workflow ends quietly and does nothing.

## Make it yours

Everything is in [config.toml](config.toml), with a comment above each setting. After a change, look at it with `python -m scrumbot run --dry-run`, then commit and push the file.

| To do this | Change |
|---|---|
| Turkish or English page | `language` |
| Another title | `title = "{dd}.{mm}.{yy} Daily notes"` |
| Remove or reorder sections | `sections`. Two names in their own `[ ]` stand side by side |
| The same to-dos every day | `todos = ["Water the plants"]` |
| Start with an empty list each day | `carry_unfinished = false` |
| Your own quotes | edit `quotes/en.txt`, one `quote \| author` per line |
| Your own line of the day | fill `inspiration` and add `"inspiration"` to `sections` |
| Other headings | [scrumbot/labels.py](scrumbot/labels.py) |

**Carried to-dos** are copied from your newest page of the last 7 days, up to 40. Your old page is only read. Nested to-dos become one flat list.

**Budget.** Set `budget = true` and run setup once more. It asks before it adds one number column, "Total budget". Type a number on any daily page. Each new page starts with the number from the newest earlier page that has one.

**A database you already have.** Put its ID in `.env` as `DATABASE_ID` before you run setup, and give the connection access to it. It needs a title and a date column. If it has several date columns, write the right name under `[columns]`.

**From an older version of this bot.** The names `NOTION_TOKEN`, `DATABASE_ID`, `WEEKLY_DATABASE_ID` and `PARENT_PAGE_ID` still work. If `WEEKLY_DATABASE_ID` is set and `budget` is on, that database stays the source of the number: type it there, not on the daily page.

## Commands

| Command | What it does |
|---|---|
| `python -m scrumbot setup` | Connects your Notion. Safe to repeat |
| `python -m scrumbot doctor` | Checks settings, token, access and columns. Changes nothing |
| `python -m scrumbot run` | Makes today's page if there is none |
| `python -m scrumbot run --dry-run` | Prints the page here. No network |

The messages of the bot itself are in English. If something fails, it says what to do and ends with exit code 1, so GitHub marks the run as failed.

## Costs and limits

- The bot is free, and the Notion API needs no paid plan. A run sends a handful of requests, plus a few more to read the last page.
- GitHub Actions is free for public repositories. Private ones have a [monthly allowance](https://docs.github.com/en/billing/concepts/product-billing/github-actions); this job runs once a day.
- Your notes go only to Notion. GitHub stores the two secrets, and the log shows no page link and no text from your page.
- "Today's page" means an entry with today's date in the same database. If you make one by hand first, the bot leaves it alone and adds none.
- If a database has more than one data source, the bot uses the first.

## Troubleshooting

| Message | What to do |
|---|---|
| `NOTION_TOKEN is not set` | Run setup. On GitHub, check the spelling of the secret |
| `Notion does not accept the token` | Copy the token again from the **Configuration** tab and run setup |
| `Notion cannot find the parent page` or `the daily database` | The connection has no access. Repeat step 3 |
| `The connection is not allowed to do this` | Turn on read, update and insert content on the **Configuration** tab |
| `I cannot find a page ID in that` | Paste the link from **Share**, **Copy link** |
| `I cannot tell which date column` | Run `doctor` to see your columns and write the name under `[columns]` |
| `config.toml: unknown setting` | A typing mistake in `config.toml` |
| `config.toml: ... is not a timezone` | Use a name like `Europe/Berlin` |
| `Notion has a problem right now` | Run it again later. It looks for today's page first |
| `No module named 'notion_client'` | Run `python -m pip install -r requirements.txt` with the same `python` |
| The page has yesterday's date | Set `timezone` in `config.toml` |

## Contributing and safety

See [CONTRIBUTING.md](CONTRIBUTING.md). If a token leaks, or you find a security problem, see [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE). Made by [Batuhan Odabaşoğlu](https://batuhanodabasoglu.com). This project is not made or approved by Notion.
