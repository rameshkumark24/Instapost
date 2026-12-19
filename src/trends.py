"""What people in India and the US are searching for today, for the memes and the news card.

Google Trends' daily RSS, one feed per country, official and keyless: the
searches that spiked today, each with the headlines saying why. Until 7 Dec 2026
the memes also read the day's top tech stories, which the news build left
behind for them; since 19 Dec the news card explains one of these trends.

The formats the memes are drawn on are not fetched: they are a fixed, measured
set in meme_formats.py. A feed that fails is logged and left out.
"""
from __future__ import annotations

import logging
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import requests

from . import config as cfg

log = logging.getLogger(__name__)

TRENDS_URL = "https://trends.google.com/trending/rss?geo={geo}"
_HT = "{https://trends.google.com/trending/rss}"


@dataclass(frozen=True)
class Trend:
    title: str
    where: str              # the country it is trending in: "IN" or "US"
    context: str = ""       # the headlines saying why it is trending, " / " between them
    traffic: str = ""       # Google's rough search count, such as "200K+"
    sources: tuple[str, ...] = ()   # the outlets those headlines are from, each once


def latin(text: str) -> bool:
    """Mostly Latin script. The page is in English, and a joke hung on a title
    the reader cannot read is no joke. Accented letters still count."""
    letters = [c for c in text if c.isalpha()]
    latin_letters = sum(unicodedata.name(c, "").startswith("LATIN") for c in letters)
    return bool(letters) and latin_letters / len(letters) >= 0.8


def _get(url: str) -> requests.Response:
    r = requests.get(url, timeout=cfg.HTTP_TIMEOUT, headers={"User-Agent": cfg.USER_AGENT})
    r.raise_for_status()
    return r


def parse_trends(xml: bytes, geo: str) -> list[Trend]:
    # A feed never needs a DTD. Refusing one rules out entity-expansion tricks
    # outright, rather than trusting the parser to survive them.
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise ValueError("feed declares a DTD")
    out = []
    for item in ET.fromstring(xml).iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        # Every headline Google gives, each once, not only the first: the first
        # is often about another story, and a tragedy may show only in the
        # last. On 7 Dec 2026 "spain u-17 vs argentina u-17" led with a betting
        # tip on Italy and Brazil, and only the third headline on "gary hall
        # jr." said he had lost his home in the LA fires.
        news = list(item.iter(f"{_HT}news_item"))
        heads = ((n.findtext(f"{_HT}news_item_title") or "").strip() for n in news)
        context = " / ".join(dict.fromkeys(h for h in heads if h))
        # The news card names where its facts came from.
        outlets = ((n.findtext(f"{_HT}news_item_source") or "").strip() for n in news)
        sources = tuple(dict.fromkeys(s for s in outlets if s))
        traffic = (item.findtext(f"{_HT}approx_traffic") or "").strip()
        out.append(Trend(title=title, where=geo, context=context, traffic=traffic, sources=sources))
    return out[: cfg.MEME_TRENDS_PER_GEO]


def gather() -> tuple[list[Trend], list[str]]:
    """Every trend that could be fetched, and what could not."""
    trends: list[Trend] = []
    problems: list[str] = []
    for geo in cfg.MEME_TREND_GEOS:
        try:
            got = parse_trends(_get(TRENDS_URL.format(geo=geo)).content, geo)
            log.info("google trends %s: %d", geo, len(got))
            trends += got
        except Exception as exc:
            log.warning("google trends %s failed: %s", geo, exc)
            problems.append(f"Google Trends {geo} unavailable ({type(exc).__name__})")
    return trends, problems
