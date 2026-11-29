# Latxi site

Public site of Latxi for Android, at https://zstars.github.io/latxi-site/ (GitHub Pages from `main`).

| Path | What it is |
|---|---|
| `index.html` | Home page: what Latxi is, link to Google Play and to the guides |
| `privacy/` | Privacy policy (copy of `play/privacy-policy.html` in the app repository) |
| `borrar-cuenta/` | Account deletion page (Play's account deletion URL) |
| `euskera/` | Basque grammar guides for Spanish speakers, generated (see below) |
| `sitemap.xml` | Generated with the guides; submit it in Search Console |

## Guides

Sources are in `_src/euskera/*.html` (Jekyll ignores `_src`). Rebuild after any change, with the app repository
checked out next to this one:

```sh
python3 tools/build_guides.py
```

It writes `euskera/<slug>/index.html`, `euskera/index.html` and `sitemap.xml`, and copies the recorded clips each
page uses into `euskera/audio/` (Maider and Antton, HiTZ, Apache-2.0, the same files as the app). A Basque line
gets a play button only if the course has a clip for it, so every line with a button is a course sentence. If a
line has no clip the build fails and lists it; remove its `{{…}}` or use a course sentence instead.

The guides are based on the app's grammar cards. Basque written only in the guides' prose (not course sentences) is
listed in the app repository's `play/README.md` for the Basque teacher's review.
