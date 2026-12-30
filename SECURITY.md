# Security

## Report a problem

Please do not open a public issue. On GitHub open the **Security** tab of this repository and press **Report a vulnerability**. Only the maintainer can read it. Never include your token.

Only the newest version gets fixes.

## If your token leaks

1. In the [Notion developer portal](https://app.notion.com/developers/connections) open your connection, **Configuration** tab, and refresh the token. The old one should stop working; check with `python -m scrumbot doctor`.
2. Run `python -m scrumbot setup` with the new token and update the `NOTION_TOKEN` secret on GitHub.
3. If it was in a commit, treat it as public. Deleting the file does not remove it from the history.

## What the token can do

It reaches only the pages you connected, with the permissions you gave. Connect one page, not your whole workspace. The token is stored in `.env` on your computer, which git ignores, and in your GitHub secrets.
