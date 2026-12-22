#!/usr/bin/env python3
"""Builds the Basque guides: euskera/ (in Spanish) from _src/euskera/*.html, en/ from _src/en/*.html and fr/ from _src/fr/*.html.

Each source starts with `key: value` lines (title, description, h1, lead, order; optional cta: no
leaves out the closing «Practícalo en Latxi» box; optional pair: a name shared by the same guide in other
languages, for the hreflang links), then `---`, then the body.
In the body:
  {{text}}                 a play button for the app's recorded clip of `text` (Maider's voice)
  {{?text}}                the same, but without a button (and without failing) if there is no clip
  <ex> v | eu | es </ex>   a list of examples, one per line; v is f (Maider) or m (Antton)
  <numbers 21 100>         a grid with those numbers in Basque; <numbers 1 20 audio> adds the play buttons
The home pages en/index.html and fr/index.html are written by hand; the list between their guides marks is filled in here.

Audio comes from the app's assets (assets/audio/<voice>/<clip>.m4a, named as in core/Speech.kt), so a Basque line
only gets a button if the course has it. Lines without a clip are listed and the build fails, unless
--allow-missing is given (then they are shown without a button).

Usage: python3 tools/build_guides.py [--assets ../latxi-android/app/src/main/assets] [--allow-missing]
"""
import argparse, hashlib, html, re, shutil, sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
BASE = "https://zstars.github.io/latxi-site/"
# Play links say where the visit came from (Play Console > acquisition > tracked channels, UTM): campaign "guide".
PLAY = "https://play.google.com/store/apps/details?id=com.lr.latxi&amp;referrer=utm_source%3Dlatxi-site%26utm_campaign%3Dguide"
# The words around each guide, by language. "play" is the campaign in the Play link; "hl" opens the store in that language.
LANGS = {
    "es": dict(out="euskera", locale="es_ES", listen="Escuchar", nav=("euskera/", "Guías de euskera"), home="", more="Más guías", play=PLAY,
               voices='El audio usa las voces de Maider y Antton, creadas con la tecnología de síntesis de voz de <a href="https://huggingface.co/HiTZ">HiTZ (EHU)</a>, licencia Apache-2.0. Las mismas que se oyen en la app.</p>',
               foot=("Latxi es un proyecto personal de LR", "Privacidad")),
    "en": dict(out="en", locale="en_US", listen="Listen", nav=("en/", "Learn Basque"), home="en/", more="More guides",
               play=PLAY.replace("&amp;referrer", "&amp;hl=en&amp;referrer") + "-en",
               voices='The audio uses the voices of Maider and Antton, made with speech synthesis technology from <a href="https://huggingface.co/HiTZ">HiTZ (EHU)</a>, Apache-2.0 license. They are the same voices you hear in the app.</p>',
               foot=("Latxi is a personal project by LR", "Privacy"),
               cta=("Practice it in Latxi", "Latxi is a free Android app with no ads for learning Basque in five-minute lessons, with the grammar explained in English.", "Get it on Google Play")),
    "fr": dict(out="fr", locale="fr_FR", listen="Écouter", nav=("fr/", "Apprendre le basque"), home="fr/", more="Autres pages",
               play=PLAY.replace("&amp;referrer", "&amp;hl=fr&amp;referrer") + "-fr",
               voices='Les voix de Maider et d’Antton ont été créées avec la technologie de synthèse vocale de <a href="https://huggingface.co/HiTZ">HiTZ (EHU)</a>, licence Apache-2.0. Ce sont les mêmes que dans l’application.</p>',
               foot=("Latxi est un projet personnel de LR", "Confidentialité"),
               cta=("Entraîne-toi avec Latxi", "Latxi est une application Android gratuite et sans publicité pour apprendre le basque avec des leçons de cinq minutes, avec la grammaire expliquée en français.", "Télécharger sur Google Play")),
}
# Hand-written pages that have a counterpart among the guides.
PAIRS = {"app": {"en": "en/duolingo-basque/"}}
PUNCT = re.compile(r'[.,!?¡¿;:«»"“”…()]')


def clip(text):
    key = re.sub(r"\s+", " ", PUNCT.sub(" ", text.lower().replace("’", "'"))).strip()
    return hashlib.sha1(key.encode()).hexdigest()[:12]


PLAY_ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5v13l11-6.5z" fill="currentColor"/></svg>'


ONES = "bat bi hiru lau bost sei zazpi zortzi bederatzi hamar hamaika hamabi hamahiru hamalau hamabost hamasei hamazazpi hemezortzi hemeretzi".split()
TWENTIES = {20: "hogei", 40: "berrogei", 60: "hirurogei", 80: "laurogei"}


def number(n):
    if n < 20:
        return ONES[n - 1]
    if n == 100:
        return "ehun"
    base = n // 20 * 20
    return TWENTIES[base] + (f"ta {ONES[n - base - 1]}" if n > base else "")


def french(text):
    """No-break spaces where French puts them, outside the tags."""
    return "".join(t if t.startswith("<") else re.sub(r" (?=[:!?;»])|(?<=«) ", "\u00a0", t) for t in re.split(r"(<[^>]*>)", text))


class Build:
    listen = "Escuchar"

    def __init__(self, assets, allow_missing):
        self.assets, self.allow_missing = assets, allow_missing
        self.used, self.missing = set(), []

    def button(self, text, voice="f"):
        c = clip(text)
        if not (self.assets / "audio" / voice / f"{c}.m4a").exists():
            self.missing.append(text)
            return ""
        self.used.add((voice, c))
        return (f'<button class="say" type="button" data-clip="{voice}/{c}" '
                f'aria-label="{self.listen}: {html.escape(text)}">{PLAY_ICON}</button>')

    def numbers(self, first, last, audio):
        """A number without a recorded clip has no button: these grids never fail the build."""
        def item(n):
            has = audio and (self.assets / "audio/f" / f"{clip(number(n))}.m4a").exists()
            return f'<li><b>{n}</b> {self.button(number(n)) if has else ""}<span lang="eu">{number(n)}</span></li>'
        return f'<ul class="nums{" short" if audio else ""}">' + "".join(map(item, range(first, last + 1))) + "</ul>"

    def examples(self, block):
        items = []
        for line in block.strip().splitlines():
            voice, eu, es = (p.strip() for p in line.split("|"))
            items.append(f'<li>{self.button(eu, voice)}<span class="t"><span class="eu" lang="eu">{html.escape(eu)}</span>'
                         f'<span class="es">{html.escape(es)}</span></span></li>')
        return '<ul class="ex">\n' + "\n".join(items) + "\n</ul>"

    def body(self, src):
        src = re.sub(r"<ex>(.*?)</ex>", lambda m: self.examples(m.group(1)), src, flags=re.S)
        src = re.sub(r"<numbers (\d+) (\d+)( audio)?>", lambda m: self.numbers(int(m.group(1)), int(m.group(2)), bool(m.group(3))), src)
        src = re.sub(r"\{\{\?(.+?)\}\}", lambda m: self.button(m.group(1)) if (self.assets / "audio/f" / f"{clip(m.group(1))}.m4a").exists() else "", src)
        return re.sub(r"\{\{(.+?)\}\}", lambda m: self.button(m.group(1)), src)


def parse(path):
    head, body = path.read_text().split("\n---\n", 1)
    meta = dict(l.split(": ", 1) for l in head.strip().splitlines())
    meta["slug"] = path.stem
    meta["order"] = float(meta.get("order", 99))
    return meta, body


def page(title, description, canonical, h1, lead, content, depth, lang="es", alternates=""):
    up = "../" * depth
    t = LANGS[lang]
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{canonical}">
{alternates}<link rel="icon" type="image/png" href="{up}privacy/icon-192.png">
<meta property="og:type" content="article">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:locale" content="{t["locale"]}">
<link rel="stylesheet" href="{up}euskera/guia.css">
</head>
<body>
<header><a class="logo" href="{up}{t["home"]}">Latxi<span>.</span></a><nav><a href="{up}{t["nav"][0]}">{t["nav"][1]}</a></nav></header>
<main>
<h1>{re.sub(r"(?<=\s)-(?=\w)", "\u2011", html.escape(h1))}</h1>
<p class="lead">{re.sub(r"(?<=[\s«])-(?=\w)", "\u2011", html.escape(lead))}</p>
{content}
</main>
<footer>
<p>{t["voices"]}
<p>{t["foot"][0]} · <a href="{up}privacy/{"" if lang == "es" else "#" + lang}">{t["foot"][1]}</a></p>
</footer>
<script>
let a;document.addEventListener('click',e=>{{const b=e.target.closest('.say');if(!b)return;
document.querySelectorAll('.say.on').forEach(x=>x.classList.remove('on'));if(a)a.pause();
a=new Audio('{up}euskera/audio/'+b.dataset.clip+'.m4a');b.classList.add('on');a.onended=a.onerror=()=>b.classList.remove('on');a.play();}});
</script>
</body>
</html>
"""


CTA = f"""<section class="cta">
<h2>Practícalo en Latxi</h2>
<p>Latxi es una app gratis y sin anuncios para aprender euskera en lecciones de cinco minutos. Cada lección empieza con una ficha de gramática como estas, y si fallas, el botón «¿Por qué?» te lleva a la línea que explica tu error.</p>
<a class="btn" href="{PLAY}">Descargar en Google Play</a>
</section>"""


def cta(lang):
    if lang == "es":
        return CTA
    t = LANGS[lang]
    title, text, button = t["cta"]
    return f'<section class="cta">\n<h2>{title}</h2>\n<p>{text}</p>\n<a class="btn" href="{t["play"]}">{button}</a>\n</section>'


def related(guides, current, more="Más guías"):
    items = "".join(f'<li><a href="../{g["slug"]}/">{html.escape(g["h1"])}<span>{html.escape(g["description"].split(". ")[0].rstrip("."))}.</span></a></li>'
                    for g in guides if g["slug"] != current)
    return f'<h2>{more}</h2>\n<ul class="more">{items}</ul>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=Path, default=SITE.parent / "latxi-android/app/src/main/assets")
    ap.add_argument("--allow-missing", action="store_true")
    args = ap.parse_args()
    b = Build(args.assets, args.allow_missing)

    everything = {}
    for lang, t in LANGS.items():
        folder = SITE / "_src" / t["out"]
        everything[lang] = sorted((parse(p) for p in folder.glob("*.html")), key=lambda g: g[0]["order"]) if folder.is_dir() else []
    pairs = {k: dict(v) for k, v in PAIRS.items()}
    for lang, guides in everything.items():
        for m, _ in guides:
            if "pair" in m:
                pairs.setdefault(m["pair"], {})[lang] = f'{LANGS[lang]["out"]}/{m["slug"]}/'
    for lang, guides in everything.items():
        t, b.listen = LANGS[lang], LANGS[lang]["listen"]
        metas = [m for m, _ in guides]
        for meta, body in guides:
            content = b.body(body) + "\n" + ("" if meta.get("cta") == "no" else cta(lang) + "\n")
            if len(metas) > 1:
                content += related(metas, meta["slug"], t["more"])
            same = pairs.get(meta.get("pair"), {})
            alternates = "".join(f'<link rel="alternate" hreflang="{l}" href="{BASE}{u}">\n' for l, u in sorted(same.items())) if len(same) > 1 else ""
            d = SITE / t["out"] / meta["slug"]
            d.mkdir(parents=True, exist_ok=True)
            text = page(meta["title"], meta["description"], f'{BASE}{t["out"]}/{meta["slug"]}/', meta["h1"], meta["lead"], content, 2, lang, alternates)
            (d / "index.html").write_text(french(text) if lang == "fr" else text)
        home = SITE / t["out"] / "index.html"
        if lang != "es" and metas and home.exists():
            items = "".join(f'<li><a href="{m["slug"]}/">{html.escape(m["h1"])}<span>{html.escape(m["description"].split(". ")[0].rstrip("."))}.</span></a></li>' for m in metas)
            old = home.read_text()
            new = re.sub(r"(<!-- guides -->).*?(<!-- /guides -->)", lambda m: f'{m.group(1)}<ul class="more">{items}</ul>{m.group(2)}', old, flags=re.S)
            home.write_text(french(new) if lang == "fr" else new)
    metas = [m for m, _ in everything["es"]]
    out = SITE / "euskera"

    items = "".join(f'<li><a href="{m["slug"]}/">{html.escape(m["h1"])}<span>{html.escape(m["description"].split(". ")[0].rstrip("."))}.</span></a></li>' for m in metas)
    (out / "index.html").write_text(page(
        "Guías de euskera para hispanohablantes, con audio · Latxi",
        "Gramática del euskera de A1 y A2 explicada en castellano: izan, egon, ergativo, gustatu, pasado, futuro, partitivo y NOR-NORI-NORK. Con audio.",
        f"{BASE}euskera/", "Guías de euskera", "La gramática de los niveles A1 y A2 explicada en castellano, con tablas y ejemplos que puedes escuchar.",
        f'<ul class="more">{items}</ul>\n' + CTA, 1))

    audio = out / "audio"
    if audio.exists():
        shutil.rmtree(audio)
    for voice, c in sorted(b.used):
        (audio / voice).mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.assets / "audio" / voice / f"{c}.m4a", audio / voice / f"{c}.m4a")

    others = [f"{BASE}{p.parent.relative_to(SITE).as_posix()}/" for l in ("en", "fr") for p in sorted((SITE / l).rglob("index.html"))]
    urls = [BASE, f"{BASE}euskera/"] + [f'{BASE}euskera/{m["slug"]}/' for m in metas] + others + [f"{BASE}privacy/"]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")

    print(f"{sum(map(len, everything.values()))} guides, {len(b.used)} clips")
    if b.missing:
        print("No recorded clip for:", *sorted(set(b.missing)), sep="\n  ")
        if not args.allow_missing:
            sys.exit(1)


if __name__ == "__main__":
    main()
