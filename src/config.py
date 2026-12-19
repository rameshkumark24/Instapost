"""Single source of truth for every tunable in the pipeline.

What each card and meme is about, how many go out, and what the page never
jokes about all live here.
"""
from __future__ import annotations

import os
import re
from zoneinfo import ZoneInfo

# --- clock -----------------------------------------------------------------

TZ = ZoneInfo("Asia/Kolkata")

# --- card ------------------------------------------------------------------

CARD_W, CARD_H = 1080, 1350         # 4:5, the tallest ratio Instagram accepts
CARD_QUALITY = 90                   # JPEG. PNG containers fail on Meta's endpoint.

HEADLINE_MAX_CHARS = 78             # hard gate; longer headlines abort the run
BODY_MAX_CHARS = 240

# Shared palette only. Handle, label and accent belong to the channel -- two
# sources of truth for the same visible string is how a card ships with the
# wrong account name on it.
BRAND = {
    "ink": "#0E1116",
    "paper": "#F4F1EB",
    "accent": "#FF6B35",
    "muted": "#8A93A0",
}

# Instagram handles: letters, digits, periods and underscores, 30 at most.
_HANDLE = re.compile(r"@[A-Za-z0-9._]{1,30}")

# Placeholders are recognised by their shape, never by repeating their literal
# text here. A find-and-replace on a copied literal rewrites this check at the
# same time -- disabling it, or blocking the real handle that replaced it.
_PLACEHOLDER = re.compile(r"@__[A-Za-z0-9_]+__")


def assert_branding_ready(channel: dict) -> None:
    """Refuse to publish a card carrying a placeholder or malformed handle.

    The handle is printed on every card, and nothing downstream can tell that
    the string is wrong. Shadow builds pass so the whole path stays testable.
    Each channel is checked on its own: one account not being ready must never
    stop the other from posting (see the commit step in build.yml).
    """
    if DRY_RUN:
        return
    handle = (channel.get("handle") or "").strip()
    if _PLACEHOLDER.fullmatch(handle):
        raise RuntimeError(
            f"channel handle is still a placeholder ({handle}). "
            f"Set it in CHANNELS before going live."
        )
    if not _HANDLE.fullmatch(handle):
        raise RuntimeError(
            f"channel handle {handle!r} is not a valid Instagram handle; "
            f"expected '@' followed by letters, digits, '.' or '_'."
        )


# --- caption ---------------------------------------------------------------

CAPTION_MAX = 2200                  # Instagram's hard limit
HASHTAG_COUNT = 7                   # 5-8 relevant beats 30 sprayed

# --- channels --------------------------------------------------------------
# Each channel renders to its own folder under dist/. Both now post to one
# account, whose handle is printed on every card and meme and named in the
# prompts that write them -- so a rename is this one line.
# Renamed from @genphile.meme on 19 Nov 2026.
HANDLE = "@veralevelnanba.meme"

CHANNELS = {
    "news": {
        "template": "card.html",
        "dist": "news",
        "handle": HANDLE,
        # The card sets its own, naming the country: "WHY IT'S TRENDING IN INDIA".
        "label": "WHY IT'S TRENDING",
        "accent": "#FF6B35",
    },
    "flirt": {
        "template": "quote.html",
        "dist": "flirt",
        "handle": HANDLE,
        "label": "PICKUP LINE OF THE DAY",
        "accent": "#F0508A",
    },
}

# The news card: one of today's trends in India or the US, and why it is
# trending. It was a tech story, the "DAILY TECH BRIEF", until 19 Dec 2026.
# The countries take turns by day; the card offers the model the busiest few
# of that country's trends, and skips any it explained this week.
TREND_CARD_OPTIONS = 6
TREND_CARD_COOLDOWN_DAYS = 7
TREND_CARD_HASHTAGS = ["#trending", "#news", "#whyistrending", "#explained", "#todaysnews"]
TREND_CARD_COUNTRY_HASHTAGS = {"IN": ["#india", "#indianews"], "US": ["#usa", "#usnews"]}

# Cards drafted per batch, and the number still waiting to go out below which
# another batch is drafted. One card goes out a day, so twelve is a fortnight.
FLIRT_BATCH_SIZE = 12
FLIRT_REFILL_BELOW = 10

# Wall-clock cap on drafting per run. The first real batch took 10m36s of a
# 15-minute job; whatever is drafted in time is kept and topped up next run.
FLIRT_DRAFT_BUDGET_S = 300

# Drafting on its own (cards-draft-now) has a job to itself and nothing else to
# build, so it gets longer: the 2 Nov 2026 redraft, run under the daily
# build's 300s, gave 5 cards of the 12 asked for.
FLIRT_DRAFT_BUDGET_ALONE_S = 600

# Pickup lines and relationship humour, not tech: the cards stopped using tech
# terms on 19 Dec 2026, as the memes had on 7 Dec.
FLIRT_HASHTAGS = [
    "#pickuplines", "#flirtymemes", "#relationshipmemes", "#crushmemes",
    "#datingmemes", "#relatable", "#desimemes", "#singlelife",
]

# --- memes -------------------------------------------------------------------
# The third segment. Every meme is about something people in India or the US
# are searching for today, written for the people there, on a format they
# already know -- drawn here, ready to post. The formats themselves, and where
# every word goes on each, are in meme_formats.py. Until 7 Dec 2026 they were
# developer jokes, three a day, and they had stopped landing.

# Memes a day from each country's trends, in the order they arrive. India is
# home; the US sets most of the internet's meme agenda. Two a day, not three:
# fewer and better. When one country's feed is empty on the day -- Google
# unreachable, say -- the other makes up the total.
MEME_MIX = {"IN": 1, "US": 1}
MEME_IDEAS = sum(MEME_MIX.values())

# Google Trends countries: the same two, so no country is fetched without a share.
MEME_TREND_GEOS = list(MEME_MIX)
MEME_TRENDS_PER_GEO = 10            # the daily feed carries ten
MEME_ATTEMPTS = 2                   # writer calls a day before giving up

# The writer drafts more than the day needs -- three times each country's
# share, plus one: eight for the day's two places -- and the editor's scores
# pick the day's memes from them.
MEME_CANDIDATES_PER_IDEA = 3

# Only a meme the editor scores this or more goes out. Each country keeps its
# place with its best such meme; a place one cannot fill goes to the next best
# from the other; and a day with none sends a note listing the trends, not a
# weaker meme. The editor's rubric: 8 to 10 instantly funny, 5 to 7 a smile.
# Until 7 Dec 2026 a smile was enough -- 6 kept a place, 5 filled one -- and a
# day with nothing that good sent its best meme anyway. Fewer, better memes.
MEME_MIN_SCORE = 7

# Fewer valid candidates than this and the writer is asked once more, for
# trends it has not used yet: the editor needs a real choice. On the 6 of 18
# days from 2 to 19 Nov 2026 that came back with five or fewer, the weakest
# meme sent averaged 4.7/10; on the other 12, 6.75.
MEME_MIN_CANDIDATES = 6

MEME_CAPTION_MAX = 200              # before hashtags: a second, smaller laugh, not an essay
# How far past a box's character target a line may run before it is refused
# unread. Every format was drawn with every box at 125% of its target and all
# 23 still fitted; the renderer refuses anything that would not.
MEME_BOX_SLACK = 1.25
MEME_TREND_COOLDOWN_DAYS = 7        # a trend that runs all week gets one meme
MEME_TEMPLATE_COOLDOWN_DAYS = 3     # a format used this week is not offered again yet
MEME_MIN_FORMATS = 10               # ...unless that would leave fewer than this
MEME_LOG_DAYS = 30

# A meme's caption carries its country's tags, then the general ones,
# HASHTAG_COUNT in all: the country's come first, so the count never cuts them.
MEME_HASHTAGS = ["#memes", "#funnymemes", "#relatable", "#memesdaily", "#trending"]
MEME_COUNTRY_HASHTAGS = {"IN": ["#indianmemes", "#desimemes"], "US": ["#americanmemes", "#usa"]}

# What a meme page never jokes about, however the model frames it. Checked
# against each trend, its headline, and every word of every idea -- and every
# news card, since the page that posts it is mostly memes: on 17 Nov 2026 the
# day's card was about child-abuse imagery. Tech's own
# vocabulary is left alone on purpose: "dead code", "kill -9" and "prod
# crashed" are the page's bread and butter. "Accident" is the noun only:
# "accidentally pushed to main" is a joke, not a tragedy.
MEME_SENSITIVE = re.compile(
    r"\b(dies|died|death|deaths|killed|murder\w*|suicide|rape\w*|accidents?|"
    r"(plane|car|bus|train|helicopter) crash\w*|shooting|gunman|gunfire|stabb\w*|"
    r"terror\w*|bomb\w*|blast|war|earthquake|flood\w*|cyclone|tsunami|disaster|"
    r"victims?|funeral|obituary|rip|hospital\w*|cancer|arrest\w*|abuse\w*|"
    r"tragic|tragedy|injur\w*|maul\w*|damage\w*|9/11|csam|porn\w*|"
    r"elections?|minister|parliament|religio\w*|temple|mosque|church|riots?|protest\w*)\b",
    re.I,
)

# Developer phrases built from those same words. They are taken out before the
# check, so "fork bomb", "the OOM killer" and "my laptop died" stay jokes. The
# list began with what the check wrongly refused: a dozen everyday phrases,
# and two real tech stories ("Flooded by Agents", "My AI Agent Dies").
DEV_PHRASES = re.compile(
    r"\b(fork|zip|logic) bombs?\b|\b(blue screen|ping) of death\b|\bdeath march\w*|"
    r"\boom[- ]?kill\w*|"
    r"\bkill(s|ed|ing)? (the |my |our |a |every )?"
    r"(build|process|job|pod|container|server|session|tab|branch|test|query|thread)s?\b|"
    r"\b(process|daemon|server|laptop|build|container|pod|job|agent|test|script|session|connection|"
    r"battery|disk|drive|pipeline|cluster|node|vm|kernel|app|phone)s? (dies|died)\b|"
    r"\bdisaster recovery\b|\bleader elections?\b|\bblast radius\b|"
    r"\b(flame|browser|editor|format|console|tab|holy) wars?\b|\bwar (rooms?|files?)\b|"
    r"\bsyn flood\w*|\bflood(s|ed|ing)? (by|with) (agents?|bots?|requests?|traffic|prs|pull requests|"
    r"alerts|issues|spam|tickets|notifications|emails)\b|"
    r"\brip(s|ped|ping)? out\b",
    re.I,
)


def off_limits(text: str) -> bool:
    """Whether the text touches a subject the page never jokes about."""
    return bool(MEME_SENSITIVE.search(DEV_PHRASES.sub(" ", text)))

# --- language model -----------------------------------------------------------
# Tried in order. A model that answers "not found" has been retired, so the
# next one is tried; a rejected key stops the chain, since no other model on
# that provider will take it. gemini-2.0-flash sat here until Google shut it
# down on 1 June 2026, and nothing noticed because every copy of the call
# swallowed the error. When a model is announced for retirement, drop it.
#
# Checked against Google's pricing and deprecations pages and Groq's free-plan
# table on 10 Oct 2026. All three Gemini models are "Free of charge" on the
# free tier, and each has its own daily quota (about 20 requests), so a flirt
# refill that exhausts one moves on to the next. gemini-3.7-flash left the
# list because Google now routes it to 3.8: the same model and the same quota
# make no fallback. gemini-2.5-flash is served only to keys that used it
# before. Groq shut llama-3.3-70b-versatile down on 16 Aug 2026; gpt-oss-120b
# is its named replacement, and is on Groq's free plan. Three plus one is the
# most the job's time limit allows -- see Timeouts in the tests.
#
# Changing either list means checking the pricing page first: the tests hold
# these to the models last confirmed free (FreeToRun).
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
GROQ_MODELS = ["openai/gpt-oss-120b"]

# --- behaviour -------------------------------------------------------------

def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in {"1", "true", "yes"}


# Shadow mode: run the whole pipeline, publish nothing. Keep this on for the
# first few nights. The Worker refuses to publish while post.json says dry_run.
DRY_RUN = _flag("DRY_RUN", True)

# Send a Telegram receipt on success as well as failure. With nobody watching
# the pipeline, silence on success is indistinguishable from a dead pipeline.
NOTIFY_ON_SUCCESS = _flag("NOTIFY_ON_SUCCESS", True)

USER_AGENT = "instapost-nightly/1.0 (+https://github.com/)"
HTTP_TIMEOUT = 20

# Language-model calls get their own, longer limit. Current Flash models think
# before answering, and a non-streaming reply arrives only once they finish, so
# a 20s limit abandons slow-but-working calls and retries them on the next
# model. The first real batch took 636s for 12 cards (~53s each) while no line
# failed a gate. The worst case -- every model timing out -- is checked against
# the build job's time limit in tests/test_pipeline.py.
LLM_CONNECT_TIMEOUT_S = 10
LLM_TIMEOUT_S = 45
