# Website Monitor Bot

A self-hosted Telegram bot that watches a list of websites for **any change to their HTML** and notifies you when something updates. Each Telegram user manages their own private list of URLs — there is no shared state between users.

Inspired by [flathunters/flathunter](https://github.com/flathunters/flathunter), but with a much narrower core: generic HTML-change detection over Telegram only.

---

## How it works

- The bot exposes 6 commands on Telegram (see [Commands](#commands)).
- Every URL you add is fetched once an hour. For HTML pages, the visible text is extracted, whitespace-normalized and hashed as a sorted set of lines (SHA-256) — so shuffled content blocks, rotating tokens and inline-style noise don't count as changes. Non-HTML responses are hashed as raw bytes.
- On the next check, if the hash differs from the previous one, you get a Telegram message:

  > Hey!
  > Seems like something changed here:
  > `<URL>`
  > Have a look!

- All user data lives in a single SQLite file. Every row is keyed by Telegram user ID, so users only ever see their own URLs and notifications. The DB is mounted as a Docker volume so it survives container restarts.

---

## What you'll need

- A **Telegram account**
- **Docker** and **Docker Compose** installed on your server (for production)
- **Python 3.11+** on your laptop (only for local testing without Docker)

---

## Step 1 — Create your Telegram bot with BotFather

1. Open Telegram and search for **@BotFather**. It's the official bot Telegram uses to create other bots.
2. Send `/start`, then send `/newbot`.
3. BotFather asks for a **display name** (e.g. `My Website Watcher`) — this is what users see at the top of the chat.
4. Then it asks for a **username** ending in `bot` (e.g. `my_website_watcher_bot`). This must be globally unique on Telegram.
5. BotFather replies with a message containing your **HTTP API token**, looking like:
   ```
   123456789:AAH-yourTokenHere_keepThisSecret
   ```
   **Keep this secret.** Anyone with this token can control your bot.

### Configure the bot's appearance and command menu

Still in the BotFather chat, run these commands one by one. They make your bot polished and discoverable:

- `/setdescription` — pick your bot, paste a short description. This shows on the bot's profile.
  > Example: *Monitors websites for changes and notifies you when they update.*

- `/setabouttext` — short tagline, shown in search results.
  > Example: *Personal website-change watcher.*

- `/setcommands` — pick your bot, then **paste exactly this block** (commands, no slashes):
  ```
  help - Show available commands
  join - Register and start monitoring
  leave - Unregister and delete all your URLs
  addurl - Add a URL to your watch list
  showurl - Show all monitored URLs
  deleteurl - Delete a URL from your list
  ```
  This populates the autocomplete menu so users see all commands when they type `/`.

- `/setjoingroups` → **Disable**. The bot is meant for 1-on-1 chats only.

- `/setprivacy` → **Enable** (the default). The bot then only sees messages directed at it.

### Find your bot

After creation, BotFather gives you a `t.me/<your_bot_username>` link. That's how you (and anyone you share the link with) opens a chat with the bot. The bot will not respond yet — it needs to be running first.

---

## Step 2 — Configure the project

1. Clone or copy this repo to your machine.
2. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
3. Open `.env` and paste your token from BotFather:
   ```
   TELEGRAM_BOT_TOKEN=123456789:AAH-yourTokenHere_keepThisSecret
   ```
4. (Optional) Adjust `CHECK_INTERVAL_MINUTES` if you don't want the default 1-hour cadence.

---

## Step 3 — Test locally (recommended before deploying)

You can run the whole thing on your laptop without Docker first.

```bash
# 1. Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Make sure .env is filled in (Step 2)

# 4. Run the bot
python main.py
```

You should see logs like:
```
[INFO] src.bot: Starting bot
[INFO] src.scheduler: Scheduler started, checking every 60 minutes
```

Now in Telegram, open the chat with your bot and send `/start`. You should see the welcome message. Try `/join`, then `/addurl https://example.com`, then `/showurl`.

To trigger a check immediately during testing, **lower the interval temporarily** in `.env`:
```
CHECK_INTERVAL_MINUTES=2
```
Restart the bot. Within 2 minutes the first check fires; it stores a baseline hash with no notification. After that, if the page changes, you'll get the message on the next 2-minute tick. Set it back to `60` before deploying.

To stop the bot, hit `Ctrl+C`.

---

## Step 4 — Deploy with Docker on your server

Once local testing works, ship it to your server.

```bash
# On the server, in the project directory
docker compose up -d --build
```

That's it. Docker Compose will:

- Build the image from the `Dockerfile`
- Start the container with `restart: unless-stopped` (auto-restarts on crash and after server reboot)
- Mount `./data` so the SQLite file persists across container rebuilds

### Useful commands

| Action                         | Command                                |
| ------------------------------ | -------------------------------------- |
| View live logs                 | `docker compose logs -f`               |
| Stop the bot                   | `docker compose down`                  |
| Restart the bot                | `docker compose restart`               |
| Rebuild after code changes     | `docker compose up -d --build`         |
| Open a shell in the container  | `docker compose exec bot /bin/bash`    |
| Inspect the database           | `sqlite3 data/bot.db`                  |

### Updating

```bash
git pull               # or copy new files
docker compose up -d --build
```

The `./data` volume keeps your SQLite database, so users and URLs are preserved.

### Backups

The whole state is one file: `./data/bot.db`. To back up, just copy it:

```bash
cp data/bot.db data/bot.db.$(date +%F).bak
```

---

## Commands

All commands work in the 1-on-1 chat with your bot.

| Command       | What it does                                                                                                  |
| ------------- | ------------------------------------------------------------------------------------------------------------- |
| `/start`      | Auto-fired when a user opens the bot for the first time. Shows a welcome message and the command list.        |
| `/help`       | Lists all available commands.                                                                                 |
| `/join`       | Registers the user. Required before adding URLs.                                                              |
| `/leave`      | Unregisters the user **and deletes all their saved URLs**. No confirmation step — it's instant.               |
| `/addurl <url>` | Adds a URL to the user's watch list. The URL must start with `http://` or `https://`.                       |
| `/showurl`    | Lists all the user's URLs, numbered from 1.                                                                   |
| `/deleteurl`  | Two-step: shows the numbered list, then waits for the user to send a number. Send `/cancel` to abort.         |

---

## Project layout

```
website-monitor-bot/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── main.py                  # Top-level entry point
├── src/
│   ├── __init__.py
│   ├── bot.py               # Wires everything together; Telegram polling loop
│   ├── config.py            # Loads env vars
│   ├── database.py          # SQLite layer, scoped by Telegram ID
│   ├── handlers.py          # All command handlers + /deleteurl conversation
│   ├── monitor.py           # HTTP fetch + normalized text hashing
│   └── scheduler.py         # Hourly check loop, sends Telegram notifications
└── data/                    # Created at runtime, holds bot.db (Docker volume)
```

---

## Known limitations & tuning notes

1. **Change detection works on visible text, not markup.** HTML is parsed with BeautifulSoup; scripts, styles and attributes are ignored, and the remaining text lines are deduplicated and sorted before hashing. Consequences:
   - Sites that shuffle content blocks per request, rotate CSRF tokens or randomize inline styles do **not** trigger false alarms.
   - A section that re-displays random excerpts of text that already exists elsewhere on the page (e.g. a "quotes" teaser) does not trigger either.
   - Any added, removed or edited *text* still triggers — including a counter changing from `12` to `13`.
   - Trade-offs: a change that *only* reorders text, or adds an exact duplicate of an existing line, is invisible. A visible timestamp ("last updated 3 minutes ago") still causes noise; refine `hash_html` in `monitor.py` with a site-specific selector if needed.

2. **JavaScript-rendered pages are not executed.** This bot fetches raw HTML. Single-page apps that hydrate everything client-side will look identical every time. For those you'd need a headless browser (Playwright/Selenium) — out of scope here, but a sensible next step.

3. **First check after `/addurl` is silent.** It establishes a baseline hash. You only get notifications for *subsequent* changes.

4. **One worker, no concurrency.** URLs are checked sequentially in a single loop. Plenty fast for hundreds of URLs at hourly cadence; if you grow past that, parallelise with `asyncio.gather` and an HTTP client like `httpx`.

5. **No rate limiting against you.** If you scrape the same site aggressively (e.g. `CHECK_INTERVAL_MINUTES=1` against a small site), you may get blocked. Default of 60 minutes is polite.

---

## Troubleshooting

**Bot doesn't respond to commands.**
Check the logs (`docker compose logs -f`). The most common cause is a missing or malformed `TELEGRAM_BOT_TOKEN` in `.env`.

**`TELEGRAM_BOT_TOKEN environment variable is required` on startup.**
The `.env` file isn't being loaded. Make sure it exists in the project root and has no quotes around the token value.

**No notifications even though a page clearly changed.**
- Was the URL added very recently? The first check is a silent baseline.
- Check logs for `Failed to fetch <url>` — the site might be blocking the user agent.
- Some sites return identical HTML even when content changed (server-side timestamps stripped, content loaded via JS). See limitation #1 and #2.

**`/deleteurl` doesn't seem to do anything.**
You need to *reply with a number* after the bot lists your URLs. The bot is in a multi-step conversation state until you send a number or `/cancel`.

**I want to wipe everything and start fresh.**
Stop the bot, delete `./data/bot.db`, restart. All registrations and URLs are gone.
