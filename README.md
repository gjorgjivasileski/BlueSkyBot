# BlueSkyBot

A read-only Bluesky scout bot that collects posts from the accounts a scout
account follows and saves them to `bluesky-posts.json`, in the same schema
used by [Archie the Aggregator](https://github.com/gjorgjivasileski/Archie_the_Aggregator).

The bot never posts, likes, or follows anything on Bluesky. It only reads the
scout account's home timeline via the official AT Protocol API.

## Setup

1. Create (or use) a scout Bluesky account and have it **follow** the accounts
   you want to collect.
2. Create an app password for it: https://bsky.app/settings/app-passwords
3. Add two repository secrets (Settings → Secrets and variables → Actions):
   - `BLUESKY_HANDLE` — e.g. `my-scout.bsky.social`
   - `BLUESKY_APP_PASSWORD` — the app password
4. Enable Actions (on by default). The workflow runs every 5 minutes.

## Usage

- Output lands in `bluesky-posts.json` (`{"posts": [...]}`, sorted newest first).
- Posts the scout account **reposts** land in `retweet-posts.json` (same schema) —
  repost from the scout account to curate/highlight a post.
- Map source accounts to categories in `categories.json`; unmapped handles get `"Misc"`.
- Run manually from the Actions tab (`Bluesky Scout` → `Run workflow`), or locally:

```bash
pip install requests
BLUESKY_HANDLE=... BLUESKY_APP_PASSWORD=... python bluesky_scout.py
```

## Files

- `bluesky_scout.py` — the bot
- `.github/workflows/bluesky-scout.yml` — scheduled GitHub Actions run
- `categories.json` — handle → category mapping
