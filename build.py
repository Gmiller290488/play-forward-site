#!/usr/bin/env python3
"""Builds the playforwardapp.com pages from the copy in the app repo.

The words live in play-forward-ios/docs/store/website-*.md. This script turns them into plain
HTML pages here, which are committed and served as they are (no build step on the host).

    python3 build.py                      # build, list anything still to fill in
    python3 build.py --check              # same, but fail if anything is left
    python3 build.py --ref feature/x      # copy from another branch of the app repo
    python3 build.py --source PATH        # copy from a folder on disk instead (e.g. unsaved edits)

By default the copy is read from origin/develop in the app repo (fetched first), not from
whatever branch that repo has checked out, so a feature branch can't put old copy on the site.

Names, email, date and the App Store link come from config.json. Anything else in [brackets]
in the copy is shown highlighted on the page until it's resolved in the Markdown itself.
Standard library only.
"""

import argparse
import datetime
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOMAIN = "https://playforwardapp.com"

# code, html lang, file suffix, URL prefix, native name
LANGS = [
    ("en", "en", "", "", "English"),
    ("de", "de", ".de", "de", "Deutsch"),
    ("es", "es", ".es", "es", "Español"),
    ("fr", "fr", ".fr", "fr", "Français"),
    ("it", "it", ".it", "it", "Italiano"),
    ("pt-br", "pt-BR", ".pt-BR", "pt-br", "Português (Brasil)"),
]
PAGES = ["home", "privacy", "support"]

# Short interface text that isn't in the copy files. The non-English lines need the same
# native-speaker review as the translated pages.
LABELS = {
    "en": dict(home="Home", privacy="Privacy policy", support="Support", language="Language",
               skip="Skip to content", soon="Coming soon to the App Store",
               shots=["Home: 47 days alcohol-free, with money and calories saved",
                      "SOS: a calm first step when a craving hits, with helplines a tap away",
                      "Journal: moods, cravings and good days"]),
    "de": dict(home="Start", privacy="Datenschutz", support="Support", language="Sprache",
               skip="Zum Inhalt springen", soon="Bald im App Store",
               shots=["Start: 47 Tage alkoholfrei, mit gespartem Geld und Kalorien",
                      "SOS: ein ruhiger erster Schritt, wenn das Verlangen kommt",
                      "Tagebuch: Stimmungen, Verlangen und gute Tage"]),
    "es": dict(home="Inicio", privacy="Privacidad", support="Ayuda", language="Idioma",
               skip="Ir al contenido", soon="Muy pronto en el App Store",
               shots=["Inicio: 47 días sin alcohol, con el dinero y las calorías ahorrados",
                      "SOS: un primer paso tranquilo cuando llega un antojo",
                      "Diario: estados de ánimo, antojos y días buenos"]),
    "fr": dict(home="Accueil", privacy="Confidentialité", support="Assistance", language="Langue",
               skip="Aller au contenu", soon="Bientôt sur l’App Store",
               shots=["Accueil : 47 jours sans alcool, avec l’argent et les calories économisés",
                      "SOS : un premier pas apaisé quand une envie surgit",
                      "Journal : humeurs, envies et bons jours"]),
    "it": dict(home="Home", privacy="Privacy", support="Assistenza", language="Lingua",
               skip="Vai al contenuto", soon="Presto sull’App Store",
               shots=["Home: 47 giorni senza alcol, con soldi e calorie risparmiati",
                      "SOS: un primo passo calmo quando arriva una voglia",
                      "Diario: umore, voglie e giorni buoni"]),
    "pt-br": dict(home="Início", privacy="Privacidade", support="Suporte", language="Idioma",
                  skip="Ir para o conteúdo", soon="Em breve na App Store",
                  shots=["Início: 47 dias sem álcool, com dinheiro e calorias economizados",
                         "SOS: um primeiro passo calmo quando a vontade chega",
                         "Diário: humor, vontades e dias bons"]),
}
SHOTS = ["images/01-home.jpg", "images/02-sos.jpg", "images/06-journal.jpg"]

MONTHS = {
    "en": "January February March April May June July August September October November December",
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
    "pt-br": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro",
}


def format_date(iso, lang):
    d = datetime.date.fromisoformat(iso)
    month = MONTHS[lang].split()[d.month - 1]
    if lang == "en":
        return f"{d.day} {month} {d.year}"
    if lang == "de":
        return f"{d.day}. {month} {d.year}"
    if lang in ("es", "pt-br"):
        return f"{d.day} de {month} de {d.year}"
    return f"{d.day} {month} {d.year}"


def page_path(lang_prefix, page):
    parts = [p for p in (lang_prefix, "" if page == "home" else page) if p]
    return "/" + "".join(p + "/" for p in parts)


class Renderer:
    """A small Markdown subset: headings, paragraphs, lists, quotes, rules, bold, links."""

    def __init__(self, config, lang, todos):
        self.config = config
        self.lang = lang
        self.todos = todos

    # -- inline ----------------------------------------------------------------

    def todo(self, text):
        self.todos.append(text)
        return f'<mark class="todo">{html.escape(text)}</mark>'

    def placeholder(self, inner):
        c = self.config
        key = inner.strip()
        if key == "Your name":
            return html.escape(c["name"]) if c.get("name") else self.todo(f"[{inner}]")
        if key == "support email":
            e = c.get("support_email")
            return f'<a href="mailto:{html.escape(e)}">{html.escape(e)}</a>' if e else self.todo(f"[{inner}]")
        if key == "date":
            d = c.get("last_updated")
            return format_date(d, self.lang) if d else self.todo(f"[{inner}]")
        if key.startswith("Your contact address"):
            a = c.get("contact_address")
            if a == "":
                return ""
            return html.escape(a) if a else self.todo(f"[{inner}]")
        return self.todo(f"[{inner}]")

    def link(self, text, url, plain=False):
        label = html.escape(text) if plain else self.inline(text)
        if url == "[App Store link]":
            store = self.config.get("app_store_url")
            if store:
                return f'<a class="appstore" href="{html.escape(store)}">{label}</a>'
            return f'<span class="appstore soon">{html.escape(LABELS[self.lang]["soon"])}</span>'
        if url.startswith(DOMAIN):
            rest = url[len(DOMAIN):].strip("/")
            url = "/" + (rest + "/" if rest else "")
            return f'<a href="{html.escape(url)}">{label}</a>'
        return f'<a href="{html.escape(url)}">{label}</a>'

    def inline(self, text):
        tokens = []

        def stash(s):
            tokens.append(s)
            return f"\x00{len(tokens) - 1}\x00"

        # Links first, so their text and targets are left alone by the later steps.
        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: stash(self.link(m.group(1), m.group(2))), text)
        # A name in a Settings path ("Settings → [your name] → iCloud") is part of the copy.
        text = re.sub(r"(→ )\[([^\]]+)\]", lambda m: m.group(1) + stash(f"<em>{html.escape(m.group(2))}</em>"), text)
        text = re.sub(r"\[([^\]]+)\]", lambda m: stash(self.placeholder(m.group(1))), text)

        def autolink(m):
            url = m.group(0)
            trail = ""
            while url and url[-1] in ".,;:":
                trail = url[-1] + trail
                url = url[:-1]
            return stash(self.link(url, url, plain=True)) + trail

        text = re.sub(r"https?://[^\s<)\x00]+", autolink, text)
        text = html.escape(text, quote=False)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
        return re.sub(r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], text)

    # -- blocks ----------------------------------------------------------------

    def blocks(self, lines):
        """Returns a list of (kind, html) pairs."""
        out = []
        i = 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif line.strip() == "---":
                out.append(("hr", ""))
                i += 1
            elif m := re.match(r"(#{1,6}) (.*)", line):
                level, text = len(m.group(1)), m.group(2).strip()
                body = self.inline(text)
                anchor = slug(text)
                out.append((f"h{level}", f'<h{level} id="{anchor}">{body}</h{level}>'))
                i += 1
            elif line.startswith(">"):
                quoted = []
                while i < len(lines) and lines[i].startswith(">"):
                    quoted.append(re.sub(r"^> ?", "", lines[i]))
                    i += 1
                inner = "\n".join(h for _, h in self.blocks(quoted))
                out.append(("quote", f'<aside class="urgent">\n{inner}\n</aside>'))
            elif re.match(r"[-*] ", line) or re.match(r"\d+\. ", line):
                ordered = bool(re.match(r"\d+\. ", line))
                pattern = r"\d+\. " if ordered else r"[-*] "
                items = []
                while i < len(lines) and re.match(pattern, lines[i]):
                    items.append(f"<li>{self.inline(re.sub('^' + pattern, '', lines[i]))}</li>")
                    i += 1
                tag = "ol" if ordered else "ul"
                out.append((tag, f"<{tag}>\n" + "\n".join(items) + f"\n</{tag}>"))
            else:
                para = []
                while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,6} |>|[-*] |\d+\. |---\s*$)", lines[i]):
                    para.append(self.inline(lines[i].strip()))
                    i += 1
                body = "<br>\n".join(p for p in para if p)
                if body:
                    out.append(("p", f"<p>{body}</p>"))
        return out


def slug(text):
    s = re.sub(r"\*\*|\[|\]|\(.*?\)", "", text).lower()
    return re.sub(r"[^\w]+", "-", s).strip("-")


APP_REPO = ROOT.parent / "play-forward-ios"
COPY_DIR = "docs/store"


def read_copy(source, page, suffix):
    """source is a folder on disk, or ("git", ref) to read from the app repo's history."""
    name = f"website-{page}{suffix}.md"
    if isinstance(source, tuple):
        raw = subprocess.run(["git", "-C", str(APP_REPO), "show", f"{source[1]}:{COPY_DIR}/{name}"],
                             check=True, capture_output=True, text=True).stdout
    else:
        raw = (source / name).read_text(encoding="utf-8")
    # Each translation flags itself in an HTML comment until a native speaker has checked it,
    # worded a little differently per language. Delete that comment once it's reviewed.
    comments = " ".join(re.findall(r"<!--(.*?)-->", raw, flags=re.S)).lower()
    unreviewed = bool(re.search(r"native[ -]speaker|draft translation", comments))
    raw = re.sub(r"<!--.*?-->\n?", "", raw, flags=re.S)
    return raw.splitlines(), unreviewed


def split_title(lines):
    for n, line in enumerate(lines):
        if line.startswith("# "):
            return line[2:].strip(), lines[n + 1:]
    raise ValueError("no title")


def render_home(r, lines, lang):
    title, body = split_title(lines)
    # The page footer (policy links and ©) comes from the site template instead.
    body = [l for l in body if not l.startswith("©") and not (l.count("](") >= 2 and " · " in l)]
    sections, current = [], []
    for kind, h in r.blocks(body):
        if kind == "hr":
            sections.append(current)
            current = []
        else:
            current.append((kind, h))
    sections.append(current)
    sections = [s for s in sections if s]

    hero, features, promise, note = (sections + [[], [], [], []])[:4]
    labels = LABELS[lang]
    shots = "\n".join(
        f'<img src="/{src}" alt="{html.escape(alt)}" width="550" height="1195" loading="{"eager" if n == 0 else "lazy"}">'
        for n, (src, alt) in enumerate(zip(SHOTS, labels["shots"])))

    hero_html = "\n".join(h.replace("<h2", "<p class=\"tagline\"", 1).replace("</h2>", "</p>") if k == "h2" else h
                          for k, h in hero)
    cards, card = [], []
    for kind, h in features:
        if kind == "h3" and card:
            cards.append(card)
            card = []
        card.append(h)
    if card:
        cards.append(card)
    cards_html = "\n".join(f'<article class="card">\n{chr(10).join(c)}\n</article>' for c in cards)

    content = f"""
<section class="hero">
  <div class="hero-text">
    <img class="hero-icon" src="/images/app-icon.png" alt="" width="96" height="96">
    <h1>{html.escape(title)}</h1>
    {hero_html}
  </div>
  <div class="shots">
{shots}
  </div>
</section>
<section class="features">
{cards_html}
</section>
<section class="promise">
{chr(10).join(h for _, h in promise)}
</section>
<section class="note">
{chr(10).join(h for _, h in note)}
</section>"""
    description = re.sub(r"<[^>]+>", "", next((h for k, h in hero if k == "p"), ""))
    return title, description, content


def render_doc(r, lines):
    title, body = split_title(lines)
    blocks = r.blocks(body)
    content = f'<article class="doc">\n<h1>{r.inline(title)}</h1>\n' + "\n".join(h for k, h in blocks if k != "hr") + "\n</article>"
    description = re.sub(r"<[^>]+>", "", next((h for k, h in blocks if k == "p"), ""))[:160]
    return title, description, content


def layout(lang_code, html_lang, prefix, page, title, description, content, config, langs):
    labels = LABELS[lang_code]
    here = page_path(prefix, page)
    is_home = page == "home"
    doc_title = title if is_home else f"{title} · Play Forward"
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{hl}" href="{DOMAIN}{page_path(px, page)}">' for _, hl, _, px, _ in langs)
    switcher = "\n".join(
        f'<li><a href="{page_path(px, page)}" hreflang="{hl}" lang="{hl}"'
        + (' aria-current="page"' if code == lang_code else "") + f">{name}</a></li>"
        for code, hl, _, px, name in langs)
    language_nav = "" if len(langs) < 2 else f"""<nav aria-label="{html.escape(labels['language'])}">
    <h2>{html.escape(labels["language"])}</h2>
    <ul class="langs">
{switcher}
    </ul>
  </nav>"""

    def nav_link(target, label):
        current = ' aria-current="page"' if target == page else ""
        return f'<a href="{page_path(prefix, target)}"{current}>{html.escape(label)}</a>'

    year = datetime.date.today().year
    owner = html.escape(config["name"]) if config.get("name") else '<mark class="todo">[Your name]</mark>'
    return f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(doc_title)}</title>
<meta name="description" content="{html.escape(description)}">
<meta name="theme-color" content="#F3EDE2" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#111A19" media="(prefers-color-scheme: dark)">
<meta property="og:title" content="{html.escape(doc_title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:image" content="{DOMAIN}/images/app-icon.png">
<link rel="canonical" href="{DOMAIN}{here}">
{alternates}
<link rel="alternate" hreflang="x-default" href="{DOMAIN}{page_path('', page)}">
<link rel="icon" href="/images/favicon.png" type="image/png">
<link rel="apple-touch-icon" href="/images/apple-touch-icon.png">
<link rel="stylesheet" href="/styles.css">
</head>
<body class="page-{page}">
<a class="skip" href="#main">{html.escape(labels["skip"])}</a>
<header class="site-header">
  <a class="brand" href="{page_path(prefix, 'home')}"><img src="/images/app-icon.png" alt="" width="32" height="32"><span>Play Forward</span></a>
  <nav aria-label="Play Forward">
    {nav_link("privacy", labels["privacy"])}
    {nav_link("support", labels["support"])}
  </nav>
</header>
<main id="main">
{content}
</main>
<footer class="site-footer">
  {language_nav}
  <p class="footer-links">
    {nav_link("home", labels["home"])} · {nav_link("privacy", labels["privacy"])} · {nav_link("support", labels["support"])} · <a href="https://www.apple.com/legal/internet-services/itunes/dev/stdeula/">EULA</a>
  </p>
  <p>© {year} {owner}</p>
</footer>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", default="origin/develop", help="app repo branch to read the copy from")
    parser.add_argument("--source", help="read the copy from this folder instead of git")
    parser.add_argument("--check", action="store_true", help="fail if anything is left to fill in")
    args = parser.parse_args()

    if args.source:
        source = Path(args.source)
        print(f"Copy from {source}")
    else:
        if args.ref.startswith("origin/"):
            subprocess.run(["git", "-C", str(APP_REPO), "fetch", "-q", "origin"], check=True)
        commit = subprocess.run(["git", "-C", str(APP_REPO), "log", "-1", "--format=%h %s", args.ref],
                                check=True, capture_output=True, text=True).stdout.strip()
        source = ("git", args.ref)
        print(f"Copy from {args.ref} ({commit})")
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    left, unreviewed = {}, []

    # Only the languages in config.json are published; add one once its copy is reviewed.
    published = [l for l in LANGS if l[0] in config.get("languages", ["en"])]
    for code, _, _, prefix, _ in LANGS:
        if prefix and code not in {l[0] for l in published} and (ROOT / prefix).is_dir():
            shutil.rmtree(ROOT / prefix)

    for code, html_lang, suffix, prefix, _ in published:
        for page in PAGES:
            lines, needs_review = read_copy(source, page, suffix)
            todos = []
            r = Renderer(config, code, todos)
            if page == "home":
                title, description, content = render_home(r, lines, code)
            else:
                title, description, content = render_doc(r, lines)
            out = ROOT / page_path(prefix, page).strip("/") / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(layout(code, html_lang, prefix, page, title, description, content, config, published), encoding="utf-8")
            url = page_path(prefix, page)
            if todos:
                left[url] = todos
            if needs_review:
                unreviewed.append(url)

    print(f"Built {len(published) * len(PAGES)} pages ({', '.join(l[0] for l in published)}).")
    if not config.get("app_store_url"):
        print("No App Store link yet: the home pages say it's coming soon.")
    if unreviewed:
        print(f"\nMarked NATIVE SPEAKER REVIEW REQUIRED in the copy ({len(unreviewed)}): " + ", ".join(unreviewed))
    if left:
        grouped = {}
        for url, todos in left.items():
            for t in dict.fromkeys(todos):
                grouped.setdefault(t, []).append(url)
        print(f"\nStill to fill in (highlighted on the pages):")
        for t, urls in grouped.items():
            where = ", ".join(urls) if len(urls) < 4 else f"{len(urls)} pages"
            print(f"  {t[:80]}  ({where})")
    if args.check and (left or unreviewed):
        sys.exit(1)


if __name__ == "__main__":
    main()
