# Instapost Nightly

A pipeline that picks one thing India or the US is searching for today,
explains why it is trending, renders that onto a designed card, and sends the
card and its caption to your phone. You post it.

Runs entirely on free tiers, using only official APIs.

```
daily  trends     Google Trends, India and the US       GitHub Actions
       select     the country whose turn it is; not memed or explained this week
       write      headline + why, from the trend's own headlines, checked
       render     1080x1350 JPEG via headless Chromium
       stage      commit to repo
       hand off   Telegram: the card as a file, then the caption alone

you    post       save, copy, publish on Instagram      about 2 minutes
```

The countries take turns by day. The model is shown the busiest six of that
country's trends that came with headlines, picks the one most people would
want explained, and writes only what those headlines say. The caption names
the outlets, and Telegram shows the headlines so you can check before posting.
Until 19 Dec 2026 this card was a tech story, the "DAILY TECH BRIEF".

A second card is a pickup line of the day: lines are drafted in batches from a
bank of 305 everyday double meanings -- cricket, football, exams, traffic,
sales, the weather -- and the oldest one that has not gone out yet becomes the
day's card. Until 19 Dec 2026 they were built on programming terms.

The third segment is up to two finished memes on what people are searching for
today: one on a Google trend in India, one on a trend in the US. Each is about
the trend itself -- the match, the film, the sale, the exam, the holiday --
written for the people in that country, with no jokes that need a job in tech
to get. Until 7 Dec 2026 they were developer jokes, three a day, and they had
stopped landing.

They are made the way a meme page makes them. A writer drafts eight candidates
on 23 classic formats, each shown with what the format means, what goes in each
box and a worked example; an editor, in a second call, scores them as someone
in that country would in their feed. Only a meme scored 7/10 or more goes out:
a country without one gives its place to a stronger joke from the other, and a
day without any sends a note listing the trends instead. Every
meme is then drawn here, not by Imgflip: each format's boxes were measured on
the template, so the text lands on the right person or panel, in one bold meme
font, 1080 pixels wide, with the page's handle in a corner no text uses. Each
is checked in code:
a trend it was given, a real format, every box within its limit, and nothing
about death, disaster, crime, politics or religion.

**Publishing by API is built and tested but switched off.** Instagram only
allows it through Meta's developer stack, which cost an hour of broken screens,
so [`worker/`](worker/) and [`src/gate_a.py`](src/gate_a.py) sit ready for the
day that is worth doing. Nothing in this repo can post on its own.

**Lost your files, or on a new machine?** Nothing needs doing — the build runs on
GitHub. [RECOVER.md](RECOVER.md) has the clone-and-go steps, where each key comes
from, and a briefing block for a fresh assistant session.

## What it costs

Nothing, and the tests hold it there (`FreeToRun` in
[`tests/test_pipeline.py`](tests/test_pipeline.py)): every host the code
reaches is a listed free service, every model is one confirmed free, nothing
Imgflip bills for is ever named, and every job runs on the standard runner.

| Service | Used for | Why it is free |
|---|---|---|
| GitHub Actions | The daily build and the tests | Standard runners on a public repository are not metered |
| Gemini API | Writing both cards and the memes | Free tier; `gemini-3.8-flash`, `gemini-3.6-flash` and `gemini-3.5-flash-lite` are "Free of charge" there |
| Groq (optional) | A second model provider | Free plan, no card |
| Imgflip | The 23 blank meme templates | Public images on its image host; no account, no key |
| Telegram | Delivery | The Bot API is free |
| Google Trends | What India and the US are searching for, with each trend's headlines | A public feed |
| Google Fonts | The cards' and memes' typefaces | Free |

Three things would start a bill, and each is something only you can do:

- **Turning on billing for the Google project behind the Gemini key.** The
  free tier ends where Cloud Billing begins. Google AI Studio's API keys page
  shows which plan a key is on; it should say free.
- **Adding a card, or a paid plan, on Groq.** With no card on file there is
  nothing to charge. (Imgflip is no longer an account at all.)
- **Making the repository private.** Actions minutes are then counted against
  a monthly allowance.

The Cloudflare publisher in `worker/` is not deployed, so it costs nothing either.

## Layout

| Path | What it does |
|---|---|
| [`src/config.py`](src/config.py) | Every tunable. Countries, how many go out, brand, limits, what is off-limits. |
| [`src/guard.py`](src/guard.py) | What today's build still needs, asked before anything is installed |
| [`src/trend_card.py`](src/trend_card.py) | The news card: which trend to explain, the prompt, and every check on the reply |
| [`src/llm.py`](src/llm.py) | The one place a free-tier model is asked, falling back model by model |
| [`src/render.py`](src/render.py) | Jinja2 + Playwright → JPEG, with the safety gates |
| [`src/preflight.py`](src/preflight.py) | Instagram's limits, checked when a card is built |
| [`src/ledger.py`](src/ledger.py) | Which trends the news card has explained, committed to git |
| [`src/notify.py`](src/notify.py) | Everything that reaches Telegram, escaped |
| [`src/pipeline.py`](src/pipeline.py) | Orchestrates the news card |
| [`src/flirt.py`](src/flirt.py) | Drafts pickup-line cards to the brief, gates them, and has the editor score them |
| [`src/queue.py`](src/queue.py) | The queue of drafted cards, oldest batch first |
| [`src/pipeline_flirt.py`](src/pipeline_flirt.py) | Orchestrates the pickup-line card, and tops up the queue |
| [`src/draft_cards.py`](src/draft_cards.py) | Drafts pickup-line cards outside the daily build |
| [`src/trends.py`](src/trends.py) | Google Trends for India and the US, with each trend's headlines |
| [`src/meme_formats.py`](src/meme_formats.py) | The 23 meme formats: where every box goes, what it means, a worked example |
| [`src/memes.py`](src/memes.py) | The writer, the editor, and every check on what comes back |
| [`src/meme_render.py`](src/meme_render.py) | Draws each meme on its blank template, 1080 wide |
| [`src/pipeline_memes.py`](src/pipeline_memes.py) | Orchestrates the memes |
| [`src/brand.py`](src/brand.py) | The profile kit: bio, avatar, pinned post |
| [`templates/`](templates/) | The news card, the pickup-line card, the meme page and the avatar |
| [`worker/src/index.js`](worker/src/index.js) | The publisher, built and tested but parked |

## Design notes

**Canva is the design tool, not the runtime.** Canva's Autofill API — the only
way to push text into a saved template programmatically — requires a Canva
Enterprise organisation. So you design the card in Canva once, then
`templates/card.html` reproduces it nightly with real CSS and webfonts. Same
result, no tier gate, no vendor in the hot path.

**It refuses rather than degrades.** With nobody watching the build, every stage
fails loudly instead of shipping something broken:

- nothing safe to explain, or no model answering → builds nothing that day, and says so
- headline too long, fonts missing, content overflowing → render aborts
- a reply that breaks a rule (a trend it was not offered, a link, an off-limits subject) → refused, one more try, then nothing
- a card Instagram would refuse (size, ratio, caption length) → build fails, not your post

**Silence is the alarm.** A pipeline that reports nothing on success is
indistinguishable from one that died three weeks ago, so it sends a receipt
either way.

## Controls

```bash
# build now and send it to Telegram
python -m src.pipeline          # news card
python -m src.pipeline_flirt    # pickup-line card
python -m src.pipeline_memes    # meme ideas
```

Nothing here can publish to Instagram. The Cloudflare publisher is not
deployed, and it would refuse anyway until the repository variable `LIVE` is
set to exactly `true`.

Don't like a card? Don't post it. Nothing else has to happen.
