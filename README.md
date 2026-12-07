# calxrestoration.com — static restoration

A rebuild of calxrestoration.com from the Wayback Machine capture of 18 June 2025, published as a
plain static site for GitHub Pages. The original site ran on WordPress with the Astra theme, Elementor,
Elementor Pro and ElementsKit.

## Layout

| Path | What it is |
|---|---|
| `docs/` | **The website.** GitHub Pages serves this folder as-is (`.nojekyll`, no build step on GitHub). |
| `archive/pages/` | The raw HTML of all 26 pages, as captured by the Wayback Machine. |
| `archive/assets/` | The theme and plugin CSS/JS that was captured. |
| `archive/images/` + `images.json` | The recovered images, and where each one came from. |
| `archive/vendor/` | Public releases of Elementor 3.6.7 and ElementsKit Lite 2.6.2 (the same versions the live site ran). They fill gaps in the capture. |
| `tools/fetch_images.py` | Recovers images from the Wayback Machine. Already run; re-run only to retry. |
| `tools/build.py` | Regenerates `docs/` from `archive/`. |
| `tools/static/` | `calx-static.js/.css`: small replacements for Elementor Pro scripts that weren't captured. |
| `MISSING_IMAGES.md` | Every image that still needs replacing, with the pages it appears on. |
| `IMAGE_AUDIT.md` + `image-audit.json` | Everything taken off the pages because its image is missing, page by page. |
| `tools/prune_images.py` | The build step that removes those elements (the archive itself is never changed). |

## Rebuilding

```sh
pip install pillow          # only needed for tools/make_logo.py
python3 tools/build.py      # wipes and regenerates docs/
cd docs && python3 -m http.server 8000   # preview at http://localhost:8000
```

## Publishing on GitHub Pages

1. Push this repository to GitHub.
2. Go to Settings → Pages → *Deploy from a branch*, choose `main` and `/docs`.
3. Later, for the real domain: add a `docs/CNAME` file containing `calxrestoration.com`, then point
   DNS at GitHub Pages. All links are relative, so the site works both at `user.github.io/repo/`
   and at the custom domain.

## What's recovered and what isn't

* **Text and page structure:** complete for all 26 pages.
* **Header, footer, home page and global styling:** complete, and matches the original.
* **Inner-page layout CSS:** Elementor generated one CSS file per page, and 24 of these were never
  captured. These pages fall back to Elementor's default styles. Columns and grids still lay out
  correctly, but some spacing, colours and background images set on those pages are lost.
* **Images:** 237 of 402 recovered (some are owner photos standing in for the originals). The other 165
  are not shown: missing gallery photos and images are taken off the pages, and a case study or section
  left with no images is removed with them. Sections that still carry real text keep the text.
  `IMAGE_AUDIT.md` records every removal. To restore one, save the photo at
  `archive/images/<original path>` (listed in `MISSING_IMAGES.md`) and rebuild: it reappears in place.
* **Contact form:** there's no server on GitHub Pages. For now the form opens the visitor's email app,
  addressed to calxrestoration@gmail.com. A form service such as Formspree can replace this later.
* **YouTube videos and the Google map:** embedded from YouTube and Google, so they still work.
* **Not carried over:** WordPress admin, RSS feeds, the REST API, emoji script, and the old
  Universal Analytics tag (Google shut that service down in 2023).

## Content worth reviewing with the owners

* The home page "Testimonials" block was still Elementor placeholder text on the live site
  ("Review Text / Testimonial #1").
* `/decorative-plasterwork-draft/` and `/author/derekd/` were publicly reachable but look unintended.
* The footer still says "© 2021".
