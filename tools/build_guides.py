#!/usr/bin/env python3
"""Builds the Basque grammar guides under euskera/ from _src/euskera/*.html.

Each source starts with `key: value` lines (title, description, h1, lead, order; optional cta: no
leaves out the closing «Practícalo en Latxi» box), then `---`, then the body.
In the body:
  {{text}}                 a play button for the app's recorded clip of `text` (Maider's voice)
  <ex> v | eu | es </ex>   a list of examples, one per line; v is f (Maider) or m (Antton)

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
PUNCT = re.compile(r'[.,!?¡¿;:«»"“”…()]')


def clip(text):
    key = re.sub(r"\s+", " ", PUNCT.sub(" ", text.lower().replace("’", "'"))).strip()
    return hashlib.sha1(key.encode()).hexdigest()[:12]


PLAY_ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5v13l11-6.5z" fill="currentColor"/></svg>'


class Build:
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
                f'aria-label="Escuchar: {html.escape(text)}">{PLAY_ICON}</button>')

    def examples(self, block):
        items = []
        for line in block.strip().splitlines():
            voice, eu, es = (p.strip() for p in line.split("|"))
            items.append(f'<li>{self.button(eu, voice)}<span class="t"><span class="eu" lang="eu">{html.escape(eu)}</span>'
                         f'<span class="es">{html.escape(es)}</span></span></li>')
        return '<ul class="ex">\n' + "\n".join(items) + "\n</ul>"

    def body(self, src):
        src = re.sub(r"<ex>(.*?)</ex>", lambda m: self.examples(m.group(1)), src, flags=re.S)
        return re.sub(r"\{\{(.+?)\}\}", lambda m: self.button(m.group(1)), src)


def parse(path):
    head, body = path.read_text().split("\n---\n", 1)
    meta = dict(l.split(": ", 1) for l in head.strip().splitlines())
    meta["slug"] = path.stem
    meta["order"] = int(meta.get("order", 99))
    return meta, body


def page(title, description, canonical, h1, lead, content, depth):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{canonical}">
<link rel="icon" type="image/png" href="{up}privacy/icon-192.png">
<meta property="og:type" content="article">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:locale" content="es_ES">
<link rel="stylesheet" href="{up}euskera/guia.css">
</head>
<body>
<header><a class="logo" href="{up}">Latxi<span>.</span></a><nav><a href="{up}euskera/">Guías de euskera</a></nav></header>
<main>
<h1>{re.sub(r"(?<=\s)-(?=\w)", "\u2011", html.escape(h1))}</h1>
<p class="lead">{re.sub(r"(?<=[\s«])-(?=\w)", "\u2011", html.escape(lead))}</p>
{content}
</main>
<footer>
<p>El audio usa las voces de Maider y Antton, creadas con la tecnología de síntesis de voz de <a href="https://huggingface.co/HiTZ">HiTZ (EHU)</a>, licencia Apache-2.0. Las mismas que se oyen en la app.</p>
<p>Latxi es un proyecto personal de LR · <a href="{up}privacy/">Privacidad</a></p>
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


def related(guides, current):
    items = "".join(f'<li><a href="../{g["slug"]}/">{html.escape(g["h1"])}<span>{html.escape(g["description"].split(". ")[0].rstrip("."))}.</span></a></li>'
                    for g in guides if g["slug"] != current)
    return f'<h2>Más guías</h2>\n<ul class="more">{items}</ul>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=Path, default=SITE.parent / "latxi-android/app/src/main/assets")
    ap.add_argument("--allow-missing", action="store_true")
    args = ap.parse_args()
    b = Build(args.assets, args.allow_missing)

    guides = sorted((parse(p) for p in (SITE / "_src/euskera").glob("*.html")), key=lambda g: g[0]["order"])
    metas = [m for m, _ in guides]
    out = SITE / "euskera"
    for meta, body in guides:
        content = b.body(body) + "\n" + ("" if meta.get("cta") == "no" else CTA + "\n") + related(metas, meta["slug"])
        d = out / meta["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page(meta["title"], meta["description"], f'{BASE}euskera/{meta["slug"]}/',
                                           meta["h1"], meta["lead"], content, 2))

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

    # The English pages are written by hand under en/.
    english = [f"{BASE}{p.parent.relative_to(SITE).as_posix()}/" for p in sorted((SITE / "en").rglob("index.html"))]
    urls = [BASE, f"{BASE}euskera/"] + [f'{BASE}euskera/{m["slug"]}/' for m in metas] + english + [f"{BASE}privacy/"]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")

    print(f"{len(metas)} guides, {len(b.used)} clips")
    if b.missing:
        print("No recorded clip for:", *sorted(set(b.missing)), sep="\n  ")
        if not args.allow_missing:
            sys.exit(1)


if __name__ == "__main__":
    main()
