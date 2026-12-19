"""Render the post onto the card and screenshot it.

This is the Canva substitution. You design the card once in Canva, then this
reproduces it every night: real CSS, real webfonts, byte-reproducible output,
no API tier gate and no vendor in the hot path.

Every assertion here exists because a silently broken card is worse than no
post at all -- with nobody watching the build, the render must refuse rather
than degrade.
"""
from __future__ import annotations

import html as _html
import logging
import re
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from playwright.sync_api import sync_playwright

from . import config as cfg

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
DIST = ROOT / "dist"

MIN_HEADLINE_PX = 46        # below this the card stops looking designed
MIN_QUOTE_PX = 34           # the quote card carries more words, so it runs smaller
MIN_BYTES = 20_000          # a blank/failed render is tiny
MAX_BYTES = 8 * 1024 * 1024  # Instagram's ceiling

_env = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html"]),
)


class RenderError(RuntimeError):
    """Raised when the card cannot be produced to publishable quality."""


def render(post: dict, out: Path | None = None, channel: dict | None = None) -> Path:
    out = out or DIST / "card.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    _assert_within_contract(post)

    html = _card_html(post, channel)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--font-render-hinting=none"])
        page = browser.new_page(
            viewport={"width": cfg.CARD_W, "height": cfg.CARD_H},
            device_scale_factor=1,
        )
        page.set_content(html, wait_until="networkidle")

        # Webfonts must be resolved before the shot or Chromium silently
        # substitutes a fallback and the card ships in the wrong typeface.
        page.wait_for_function("document.fonts.ready.then(() => true)")
        page.wait_for_timeout(250)
        _assert_font_loaded(page, ['700 100px "Bricolage Grotesque"', '400 27px "Bricolage Grotesque"',
                                   '400 22px "IBM Plex Mono"'])
        page.evaluate("fit()")

        fit = page.evaluate("window.__fit")
        if not fit or fit["headlineSize"] < MIN_HEADLINE_PX:
            raise RenderError(
                f"headline shrank to {fit and fit['headlineSize']}px "
                f"(floor {MIN_HEADLINE_PX}px) -- headline too long for the card"
            )

        _assert_no_overflow(page)
        _assert_in_order(page, [".rail", ".rule", "#headline", "#body", ".footer"])

        page.screenshot(path=str(out), type="jpeg", quality=cfg.CARD_QUALITY)
        browser.close()

    _assert_file_sane(out)
    log.info("rendered %s (%.0f KB, headline %dpx)", out.name, out.stat().st_size / 1024, fit["headlineSize"])
    return out


def _card_html(post: dict, channel: dict | None = None) -> str:
    """The news card's page, exactly as it is screenshotted."""
    return _env.get_template("card.html").render(
        headline=_keep_words_whole(post["headline"]),
        body=post["body"],
        publication=post["publication"],
        date=post.get("date_label") or datetime.now(cfg.TZ).strftime("%d %b %Y").upper(),
        # A card may name its own label: the trend card says which country.
        brand={**cfg.BRAND, **(channel or cfg.CHANNELS["news"]),
               **({"label": post["label"]} if post.get("label") else {})},
        w=cfg.CARD_W,
        h=cfg.CARD_H,
    )


# A word with a hyphen inside it: "Wi-Fi", "GPT-5", "state-of-the-art".
_HYPHENATED = re.compile(r"\S*\w-\w\S*")


def _keep_words_whole(text: str) -> Markup:
    """Escape the headline, then keep each hyphenated word on one line.

    A browser may break a line after any hyphen: the 25 Oct card printed "Wi-"
    at the end of one line and "Fi" on the next, and 18 Nov split "Diffusion-"
    from "Based". A word too wide for its line makes fit() shrink the type
    instead, as any long word does. Escaped first, as the quote card's terms
    are, so nothing from a feed is ever read as markup.
    """
    escaped = _html.escape(text)
    return Markup(_HYPHENATED.sub(lambda m: f'<span class="word">{m.group(0)}</span>', escaped))


AVATAR_PX = 1080


def render_avatar(
    mark: str, mark_accent: str, channel: dict, out: Path, offset_em: float = 0.0
) -> Path:
    """Profile picture: two heavy glyphs inside the circle Instagram crops to.

    Instagram shows avatars as small as 40px and crops them round, so the mark
    is asserted to sit well inside that circle rather than trusted to.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    html = _env.get_template("avatar.html").render(
        mark=mark,
        mark_accent=mark_accent,
        accent=channel["accent"],
        brand=cfg.BRAND,
        size=AVATAR_PX,
        offset_em=offset_em,
    )
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--font-render-hinting=none"])
        page = browser.new_page(viewport={"width": AVATAR_PX, "height": AVATAR_PX}, device_scale_factor=1)
        page.set_content(html, wait_until="networkidle")
        page.wait_for_function("document.fonts.ready.then(() => true)")
        page.wait_for_timeout(250)
        _assert_font_loaded(page, ['600 400px "IBM Plex Mono"'])
        inside = page.evaluate(
            """() => {
                const r = document.getElementById('mark').getBoundingClientRect();
                const c = window.innerWidth / 2, limit = c * 0.8;
                return [[r.left, r.top], [r.right, r.top], [r.left, r.bottom], [r.right, r.bottom]]
                    .every(([x, y]) => Math.hypot(x - c, y - c) <= limit);
            }"""
        )
        if not inside:
            raise RenderError("avatar mark reaches outside the circle Instagram crops to")
        page.screenshot(path=str(out), type="jpeg", quality=cfg.CARD_QUALITY)
        browser.close()
    log.info("rendered %s (%.0f KB)", out.name, out.stat().st_size / 1024)
    return out


def _assert_within_contract(post: dict) -> None:
    """Enforce the length contract here, not just where the copy is written.

    Over-long copy does not necessarily *overflow* -- the fit script will shrink
    it to 46px across five lines, which passes every geometric check and still
    looks nothing like the design. Only an explicit limit catches that, and it
    belongs at the render boundary so nothing upstream can quietly bypass it.
    """
    headline = post.get("headline", "")
    body = post.get("body", "")

    if not headline.strip():
        raise RenderError("empty headline")
    if len(headline) > cfg.HEADLINE_MAX_CHARS:
        raise RenderError(
            f"headline is {len(headline)} chars, over the {cfg.HEADLINE_MAX_CHARS} limit"
        )
    if len(body) > cfg.BODY_MAX_CHARS:
        raise RenderError(f"body is {len(body)} chars, over the {cfg.BODY_MAX_CHARS} limit")


def _assert_font_loaded(page, specs: list[str]) -> None:
    """Chromium substitutes a fallback silently, so check the real faces.

    Each is asked for first. A face starts loading only once something uses
    it, and the news card's body face was once still on its way when
    fonts.ready said everything had loaded.
    """
    ok = page.evaluate(
        "specs => Promise.all(specs.map(s => document.fonts.load(s)))"
        ".then(() => specs.every(s => document.fonts.check(s)))",
        specs,
    )
    if not ok:
        raise RenderError(f"webfonts did not load ({specs}); card would ship in a fallback")


def _highlight(text: str, terms: list[str]) -> Markup:
    """Escape the line, then bold the terms inside it.

    Escaping first and injecting markup after is what keeps this safe: the
    quote text comes from an LLM and is never trusted as HTML.
    """
    out = _html.escape(text)
    for term in sorted(terms, key=len, reverse=True):
        if not term:
            continue
        out = re.sub(
            re.escape(_html.escape(term)),
            lambda m: f"<b>{m.group(0)}</b>",
            out,
            flags=re.IGNORECASE,
        )
    return Markup(out)


def render_quote(entry: dict, channel: dict, out: Path | None = None) -> Path:
    """Render a pickup-line card for the flirt channel."""
    out = out or DIST / channel["dist"] / "card.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)

    text = (entry.get("text") or "").strip()
    if not text:
        raise RenderError("empty quote")

    html = _env.get_template(channel["template"]).render(
        quote_html=_highlight(text, entry.get("terms") or []),
        handle=channel["handle"],
        label=channel["label"],
        accent=channel["accent"],
        brand=cfg.BRAND,
        w=cfg.CARD_W,
        h=cfg.CARD_H,
    )

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--font-render-hinting=none"])
        page = browser.new_page(
            viewport={"width": cfg.CARD_W, "height": cfg.CARD_H},
            device_scale_factor=1,
        )
        page.set_content(html, wait_until="networkidle")
        page.wait_for_function("document.fonts.ready.then(() => true)")
        page.wait_for_timeout(250)
        _assert_font_loaded(page, ['600 40px "Bricolage Grotesque"', '400 40px "Bricolage Grotesque"'])
        page.evaluate("fit()")

        fit = page.evaluate("window.__fit")
        if not fit or fit["quoteSize"] < MIN_QUOTE_PX:
            raise RenderError(
                f"quote shrank to {fit and fit['quoteSize']}px "
                f"(floor {MIN_QUOTE_PX}px) -- line too long for the card"
            )

        _assert_no_overflow(page, "#quote, .footer, .label")
        _assert_in_order(page, [".label", "#quote", ".footer"])
        page.screenshot(path=str(out), type="jpeg", quality=cfg.CARD_QUALITY)
        browser.close()

    _assert_file_sane(out)
    log.info("rendered %s (%.0f KB, quote %dpx)", out.name, out.stat().st_size / 1024, fit["quoteSize"])
    return out


def _assert_no_overflow(page, selector: str = "#headline, #body, .footer, .rail") -> None:
    """Nothing may cross the card's margins -- inside the canvas is not enough."""
    overflow = page.evaluate(
        """(sel) => {
            const frame = document.querySelector('.frame');
            const f = frame.getBoundingClientRect();
            const style = getComputedStyle(frame);
            const left = f.left + parseFloat(style.paddingLeft);
            const right = f.right - parseFloat(style.paddingRight);
            const bad = [];
            for (const el of document.querySelectorAll(sel)) {
                const r = el.getBoundingClientRect();
                const spills = r.top < -1 || r.bottom > window.innerHeight + 1
                    || r.left < left - 1 || r.right > right + 1
                    || el.scrollWidth > el.clientWidth + 1;
                if (spills) bad.push(el.id || el.className);
            }
            return bad;
        }""",
        selector,
    )
    if overflow:
        raise RenderError(f"content overflows the canvas: {', '.join(overflow)}")


def _assert_in_order(page, selectors: list[str]) -> None:
    """Each part starts below the one before it: nothing runs into its neighbour.

    The overflow check sees only the canvas edges and the side margins, so a
    headline that rose 27px into the accent rule above it passed every gate,
    on one card in six.
    """
    clash = page.evaluate(
        """(sels) => {
            const parts = sels.map(s => [s, document.querySelector(s)]).filter(([, el]) => el);
            for (let i = 1; i < parts.length; i++) {
                const above = parts[i - 1][1].getBoundingClientRect(), below = parts[i][1].getBoundingClientRect();
                if (below.top < above.bottom - 1) return `${parts[i][0]} runs ${Math.round(above.bottom - below.top)}px into ${parts[i - 1][0]}`;
            }
            return null;
        }""",
        selectors,
    )
    if clash:
        raise RenderError(f"card parts overlap: {clash}")


def _assert_file_sane(path: Path) -> None:
    size = path.stat().st_size
    if size < MIN_BYTES:
        raise RenderError(f"rendered file is only {size} bytes -- render probably failed")
    if size > MAX_BYTES:
        raise RenderError(f"rendered file is {size / 1e6:.1f} MB, over Instagram's 8 MB limit")
    with path.open("rb") as fh:
        if fh.read(2) != b"\xff\xd8":
            raise RenderError("output is not a JPEG; Meta's container endpoint will reject it")
