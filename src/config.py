"""Single source of truth for every tunable in the pipeline.

Everything that defines the account's editorial identity lives here. Changing
NICHE_TERMS is how you change lanes without touching any other module.
"""
from __future__ import annotations

import os
import re
from zoneinfo import ZoneInfo

# --- clock -----------------------------------------------------------------

TZ = ZoneInfo("Asia/Kolkata")

# --- editorial lane --------------------------------------------------------
# Weighted terms. A story's niche-fit score is the sum of the weights it hits,
# capped at 1.0. Negative terms are subtracted. This is the single knob that
# decides what the account is about.

NICHE_TERMS: dict[str, float] = {
    # AI / ML shipping news
    "llm": 0.45, "gpt": 0.35, "chatgpt": 0.35, "claude": 0.40, "gemini": 0.35, "openai": 0.40,
    "anthropic": 0.40, "transformer": 0.35, "inference": 0.35, "fine-tun": 0.35,
    "diffusion": 0.30, "embedding": 0.30, "rag": 0.30, "agent": 0.30,
    "open-weight": 0.40, "open source model": 0.45, "benchmark": 0.25,
    # developer tooling
    "compiler": 0.35, "runtime": 0.30, "framework": 0.25, "typescript": 0.30,
    "rust": 0.35, "python": 0.30, "go 1.": 0.30, "postgres": 0.35, "sqlite": 0.35,
    "kubernetes": 0.30, "docker": 0.30, "wasm": 0.35, "webassembly": 0.35,
    "release": 0.20, "v2.0": 0.15, "ships": 0.20, "launches": 0.20,
    # systems / performance
    "latency": 0.30, "throughput": 0.30, "memory leak": 0.30,
    "database": 0.30, "distributed": 0.30,
}

NICHE_NEGATIVE: dict[str, float] = {
    "crypto": 0.60, "bitcoin": 0.60, "nft": 0.70, "web3": 0.60, "token price": 0.70,
    "hiring": 0.40, "layoff": 0.25, "stock": 0.40, "ipo": 0.40, "funding round": 0.30,
    "ask hn": 0.80, "show hn": 0.30, "tell hn": 0.80, "who is hiring": 0.90,
    "elon": 0.35, "lawsuit": 0.30, "politics": 0.60,
}

# --- scoring ---------------------------------------------------------------

WEIGHTS = {"recency": 0.30, "engagement": 0.30, "fit": 0.25, "novelty": 0.15}

RECENCY_HALFLIFE_H = 36.0           # score decays to zero over this many hours

# "Fresh" means different things per source. A news story is stale in a day; a
# repo created three weeks ago is still a new project. Without this, filtering
# GitHub on created_at (rather than pushed_at) would zero out every repo, since
# almost nothing gains 150 stars within 36 hours of being created.
RECENCY_HALFLIFE_BY_SOURCE = {
    "github": 24 * 30.0,
    "arxiv": 24 * 5.0,
}

# No single source may quietly become the whole account. GitHub supplied 13 of
# the first 17 picks; this pulls a dominant source back without silencing it.
DIVERSITY_LOOKBACK = 10
DIVERSITY_FREE_SHARE = 0.34         # share below which there is no penalty
DIVERSITY_MAX_PENALTY = 0.35
# arXiv preprints win on fit alone: an abstract is dense with the lane's terms
# and carries no engagement number to lose on. 15 of the 50 cards from 1 Oct
# to 19 Nov 2026 were preprints -- dry fare for a page that is mostly memes.
# While one has gone out within the week, another scores this much less: it
# still wins a day that nothing else can.
SOURCE_COOLDOWN_DAYS = {"arxiv": 7}
SOURCE_COOLDOWN_FACTOR = 0.6

MIN_SCORE = 0.30                    # below this we publish nothing rather than junk
NOVELTY_LOOKBACK_DAYS = 30          # how far back the dedup check reaches

# Per-source engagement normalisers. HN points and GitHub stars are not
# comparable numbers, so each source declares what "a lot" looks like.
ENGAGEMENT_SCALE = {
    "hn": 400.0, "lobsters": 40.0, "devto": 300.0,
    "github": 2000.0, "arxiv": 1.0, "rss": 1.0,
}

# Sources with no engagement signal get this flat baseline so they can still
# compete on recency and fit without dominating.
ENGAGEMENT_DEFAULT = 0.45

# --- sources ---------------------------------------------------------------

HN_MIN_POINTS = 120

# Repos must be genuinely new. Sorting all of GitHub by absolute stars just
# returns the same famous repos every night -- see github_trending().
GITHUB_MIN_STARS = 150
GITHUB_MAX_AGE_D = 45
HARVEST_WINDOW_H = 48

# arXiv announces in weekday batches, so on a Monday the newest preprints are
# already three days old. A news-length window silently excludes the source
# entirely; preprints are not breaking news, so give them a wider one.
ARXIV_WINDOW_H = 120

RSS_FEEDS = {
    "TechCrunch":   "https://techcrunch.com/feed/",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/technology-lab",
    "The Verge":    "https://www.theverge.com/rss/index.xml",
}

ARXIV_CATEGORIES = ["cs.AI", "cs.LG", "cs.SE"]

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

HASHTAG_POOL = [
    "#programming", "#softwareengineering", "#devtools", "#opensource",
    "#machinelearning", "#ai", "#coding", "#backend", "#developer",
    "#technews", "#buildinpublic", "#computerscience",
]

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
        "label": "DAILY TECH BRIEF",
        "accent": "#FF6B35",
    },
    "flirt": {
        "template": "quote.html",
        "dist": "flirt",
        "handle": HANDLE,
        "label": "// TECH, BUT MAKE IT PERSONAL",
        "accent": "#F0508A",
    },
}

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

FLIRT_HASHTAGS = [
    "#programmerhumor", "#codinglife", "#devlife", "#sqljokes",
    "#programming", "#softwareengineer", "#codingmemes", "#techhumor",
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
MEME_TECH_STORIES = 8               # top-scored stories the news build leaves behind
# Where tech meme hooks come from: Hacker News, Lobsters, DEV, and the tech
# sites in RSS_FEEDS. GitHub repos and arXiv papers score well as news but make
# poor hooks: a repo name means nothing to someone scrolling. A story must also
# hit NICHE_TERMS -- a viral human-interest post on Hacker News is busy, not tech.
MEME_TECH_SOURCES = {"hn", "lobsters", "devto", "rss"}
# At least one topic term. The news verbs ("release", "ships", "launches",
# 0.20 and under) lift a story that is already on topic; alone they let
# "cards are released and resold" pass for tech news.
MEME_MIN_FIT = 0.25
MEME_ATTEMPTS = 2                   # writer calls a day before giving up

# The writer drafts more than the day needs -- three times each country's
# share, plus one: eight for the day's two places -- and the editor's scores
# pick the day's memes from them. A country keeps its share only with memes
# scored GOOD or better; every other place goes to the best of the rest from
# either country, so a passable joke on one side gives its place to a stronger
# one on the other. Below FLOOR a meme goes out only on a day that would
# otherwise have none.
MEME_CANDIDATES_PER_IDEA = 3
MEME_GOOD_SCORE = 6
# The editor's rubric puts 1 to 4 in its "bad" band: a retold headline, a
# format used backwards, a fact wrong. Five 4/10 memes went out between 3 and
# 19 Nov 2026 under a floor of 4; a day now brings two memes rather than one
# of those.
MEME_FLOOR_SCORE = 5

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
# against each trend, its headline, and every word of every idea -- and the
# title of every news story, since the page that posts the card is mostly
# memes: on 17 Nov 2026 the day's card was about child-abuse imagery. Tech's own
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

# Fetch the publisher's own og:description when a source gives us only a title.
# This is the one place the pipeline touches an arbitrary third-party URL; set
# it False to keep every outbound request inside the known source APIs.
ENRICH_FROM_SOURCE = _flag("ENRICH_FROM_SOURCE", True)

# Only sources that send no summary of their own. Anything else "enriches" into
# page boilerplate -- a GitHub repo with a terse description would become
# "Contribute to owner/repo development by creating an account on GitHub."
ENRICH_SOURCES = {"hn", "lobsters"}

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
