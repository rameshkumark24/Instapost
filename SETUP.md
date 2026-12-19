# Setup

The cards are built for you and delivered to Telegram. You post them by hand,
so there is no Meta app, no token and no deploy to get working.

Times are Asia/Kolkata.

If the local files are gone, or you are on a different machine, go to
[RECOVER.md](RECOVER.md) instead — the build keeps running without this
laptop, and that file is the clone-and-go guide.

## The daily loop

| When | What |
|---|---|
| Late afternoon (the free scheduler runs hours late) | GitHub Actions builds both cards and Telegram sends each one: the image as a file, then the caption as its own message |
| Whenever suits you | Save the image, hold the caption to copy it, post on Instagram |
| Right after | Up to two finished memes on today's trends: one on what India is searching for, one on the US, each written for the people there. Only a meme the editor scores 7/10 or more goes out, and a stronger joke from one country takes the other's place when that one has none. Each arrives as an image with the editor's mark out of 10, then its caption. A day with nothing that good sends "No meme today" instead |
| When one makes you laugh | Save the image and post it with the caption |
| When fewer than ten wait | A batch of pickup-line cards is drafted and scored by the editor; you see each one on the day it goes out |

Nothing in the repo can post to Instagram on its own.

## Helpers

| Step | Helper |
|---|---|
| Rebuild the profile kit (avatars, pinned cards) | `.venv/Scripts/python -m src.brand` |
| Build a card now and send it | `.venv/Scripts/python -m src.pipeline` or `-m src.pipeline_flirt` |
| Get today's meme ideas now | `.venv/Scripts/python -m src.pipeline_memes` |

---

## Phase 1 — configure the repo (30 min)

1. Create a **public** GitHub repo and push this code. Public buys unmetered
   Actions minutes, better scheduler priority, and free image hosting at
   `raw.githubusercontent.com`. Secrets stay encrypted and unreadable.
2. Edit [`src/config.py`](src/config.py):
   - `HANDLE` — the one Instagram account everything goes on. **It prints on
     every card and meme** and is named in the prompts that write them, and a
     live build refuses to run while it is still a placeholder.
   - `CHANNELS[...]["label"]` and `["accent"]`, plus `BRAND` colours, to taste.
   - `MEME_MIX` — the countries whose trends the memes and the news card are
     about, and how many memes each gets.
3. Only if you ever switch on the parked publisher: edit
   [`worker/wrangler.toml`](worker/wrangler.toml), set `REPO` to
   `youruser/yourrepo`, and pin `GRAPH_VERSION` to the current Graph API
   version. Posting by hand needs none of it.

### Local dry run

```bash
python -m venv .venv
.venv/Scripts/activate          # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
playwright install chromium
python -m src.pipeline
```

`DRY_RUN` defaults to true, so this builds `dist/news/card.jpg` and
`dist/news/post.json` and publishes nothing. Run `python -m src.pipeline_flirt`
for the second account. Open both cards and iterate on
[`templates/card.html`](templates/card.html) and
[`templates/quote.html`](templates/quote.html) until you like them.

Run the tests before you change a prompt, an editor or the safety gates:

```bash
python -m unittest discover -s tests -v
```

---

## Phase 2 — secrets (10 min)

**GitHub → Settings → Secrets and variables → Actions:**

| Secret | Required | Notes |
|---|---|---|
| `TG_TOKEN` | yes | Telegram bot token from [@BotFather](https://t.me/botfather) |
| `TG_CHAT` | yes | Your chat id from [@userinfobot](https://t.me/userinfobot) |
| `GEMINI_API_KEY` | no | Free tier at [aistudio.google.com](https://aistudio.google.com) |
| `GROQ_API_KEY` | no | Alternative to Gemini |

Without a model key nothing new gets written: the news card and the memes
send a note saying no model answered, and the pickup cards go out only while
already-drafted ones are waiting. Set at least one of the two.

Nothing else is needed. `IG_TOKEN` and the Instagram account ids only matter if
you ever switch on the publisher in [`worker/`](worker/), which is documented in
its own files and in git history.

---

## Phase 3 — watch a few days

Let the build run for a few days and read each card as a stranger would. The
question is whether you would post it, not whether the code ran.

Tune the prompts in [`src/trend_card.py`](src/trend_card.py),
[`src/flirt.py`](src/flirt.py) and [`src/memes.py`](src/memes.py), and
`MEME_SENSITIVE` in [`src/config.py`](src/config.py), based on what you see.

---

## Controls

**Skip a day** — don't post the card. Nothing else happens.

**Stop the builds** — disable the workflow in the Actions tab.

**Force a build now** — Actions → build-nightly-post → Run workflow. The card
arrives on Telegram a few minutes later.

**Get another two memes now** — Actions → meme-ideas-now → Run workflow.
Only the meme step runs, so no news card or pickup-line card is spent, and
trends already memed this week are left for others. Changing
[`.github/run-memes`](.github/run-memes) in a commit and pushing starts the same run.

**See why a candidate was left out** —
[`dist/memes/ideas.json`](dist/memes/ideas.json) keeps the day's memes with the
editor's score for each, and every reason a candidate was rejected. The drawing
is deterministic: those boxes on that format always draw the same picture.

**Add a meme format** — measure where its boxes go on the blank template, then
add it to [`src/meme_formats.py`](src/meme_formats.py) with what the format means
and a worked example. Draw it once and look before trusting it: the tests check
it is complete, not that the text lands on the right person.

**Draft new pickup-line cards now** — Actions → cards-draft-now → Run
workflow, or change [`.github/run-drafts`](.github/run-drafts) in a commit. It
drafts only when fewer than ten cards are waiting, through the same editor.

**Let the news card explain a trend again this week** — delete its entry
from `state/ledger.json`. A trend is explained once a week at most
(`TREND_CARD_COOLDOWN_DAYS`), and never one the memes used this week.

**Allow a trend or template again before its cooldown** — delete its line
from `state/meme_log.json`. A trend gets one meme a week and a template rests
for three days; both are set in [`src/config.py`](src/config.py).

**Change the countries, the split, the bar or the off-limits subjects** —
`MEME_MIX` (which also sets the countries fetched), `MEME_MIN_SCORE` and
`MEME_SENSITIVE` in [`src/config.py`](src/config.py). A new country also needs
its name in `COUNTRY` in [`src/memes.py`](src/memes.py) and its hashtags in
`MEME_COUNTRY_HASHTAGS`.

**Send a pickup-line card again** — set its entry in `state/flirt_queue.json`
back to `"status": "pending"`.

---

## When it breaks

| Symptom | Cause | Fix |
|---|---|---|
| No Telegram message at all | Build failed or the run was dropped | Check the Actions log; re-run via Run workflow |
| `Instapost skipped tonight` | No trend was safe to explain, no model answered, or the card queue is empty | The message says which. Normal now and then; if "no model answered" repeats, check the key. |
| `Drafting failed` | The AI model or key is not working | The message names the reason |
| `No meme today` | Nothing the editor scored 7/10 or more | Normal on a thin day: the message says how close the best came and lists the trends, so you can make one yourself |
| `Meme ideas failed` | No model answered, or every idea failed a check | The message still lists today's trends, so you can make one yourself |
| `Missing today: could not draw idea …` in the meme message | A blank template could not be fetched, or the text was too long for its box | That meme still arrives as text, with a link to make it in Imgflip |
| `Meme ideas skipped` | Google Trends unreachable, or every trend was off-limits | Nothing; tomorrow is a new list |
| `webfonts did not load` | Google Fonts unreachable in CI | Re-run. If it recurs, vendor the fonts into `templates/` as base64 `@font-face`. |
| `headline is N chars, over the limit` | The model wrote over-long copy | Working as designed — it refused rather than ship a bad card. |

### Calendar

- **By autumn 2027** — top up `state/concepts.json`. Its 305 everyday terms
  were all unused on 19 Dec 2026: about ten months at one card a day, less the
  ones the editor keeps turning down.
- **Occasionally** — bump dependencies.

---

## Legal, in one paragraph

Publishing via the official Graph API is permitted; driving the app or website
with tools like `instagrapi` or Selenium is not, and risks the account. Keep
this system write-only to your own feed — no auto-follow, auto-like or
auto-comment. The news card explains a trend in two sentences of its own,
from the headlines alone; it never copies anyone's sentences, which is what
keeps the account clear of copyright trouble. The caption names the outlets
the headlines came from. Never put a publisher's photo on a card. Use only OFL/Apache-licensed fonts — fonts
licensed to you *through Canva* are licensed for use *inside Canva* and must
not be embedded in this renderer. Full analysis in the build plan.
