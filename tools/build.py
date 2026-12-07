"""Build the static GitHub Pages site in docs/ from the Wayback Machine capture in archive/.

  python3 tools/build.py

What it does
  * every archived WordPress page -> docs/<slug>/index.html
  * absolute calxrestoration.com links -> relative links (works on <user>.github.io/<repo>/ and on a custom domain)
  * WordPress-only bits removed (REST/xmlrpc/feeds/emoji/dead Universal Analytics tag)
  * responsive srcset variants collapsed to the single full-size file
  * CSS/JS: archived copies, gaps filled from the identical public plugin releases in archive/vendor
  * images: recovered files from archive/images. Anything that was never recovered is taken off the
    page (tools/prune_images.py): missing gallery photos, image widgets, slideshow frames, and any
    case study or section left with no images. IMAGE_AUDIT.md records every removal. To bring one
    back, save the photo at archive/images/<its original path> and run this script again.
  * docs/assets/calx-static.{js,css}: small replacements for Elementor Pro scripts that were not archived
"""
import base64, json, os, re, shutil, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prune_images

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = os.path.join(PROJECT, 'archive')
OUT = os.path.join(PROJECT, 'docs')
STATIC = os.path.join(PROJECT, 'tools', 'static')
VENDOR = os.path.join(ARCH, 'vendor')

# archived page file -> output slug ('' = home)
SLUG_FIX = {'restoration-detail%EF%BF%BC%EF%BF%BC': 'restoration-detail',
            'restoration-detail￼￼': 'restoration-detail'}
SIZE = re.compile(r'-\d+x\d+(?=\.[a-zA-Z]+$)')
ABS = re.compile(r'(?:https?:)?(\\?/\\?/)(?:www\.)?calxrestoration\.com'
                 r'((?:\\?/(?:(?!&quot;|&#0?39;|&#0?34;)[^"\'\s<>()\\]|\\/)*)?)')

images = json.load(open(os.path.join(ARCH, 'images.json')))
CANON, RECOVERED = images['canonical'], images['images']


def recovered(path):
    """An image counts as recovered if the fetch found it or a file has since been saved for it."""
    return bool(RECOVERED.get(path)) or os.path.isfile(os.path.join(ARCH, 'images', path.lstrip('/')))


MISSING = {p.lstrip('/') for p in RECOVERED if not recovered(p)}


def slug_of(page_file):
    name = page_file[:-5]
    if name == 'home':
        return ''
    return name.replace('_', '/')


def clean_path(path):
    """Site path (unescaped, may have query) -> output-relative target path."""
    path = urllib.parse.unquote(path)
    path, _, frag = path.partition('#')
    query = ''
    if '?' in path:
        path, query = path.split('?', 1)
    for bad, good in SLUG_FIX.items():
        path = path.replace(bad, good)
    if path.startswith('/wp-content/uploads/') and path in CANON:
        path = CANON[path]
    if path.startswith(('/wp-content/', '/wp-includes/')):
        query = ''  # asset cache-busters are pointless on a static host
    path = path.replace('￼', '')
    out = path.lstrip('/')
    if query:
        out += '?' + query
    if frag:
        out += '#' + frag
    return out


def rewrite_urls(html, prefix):
    def sub(m):
        slashes, path = m.group(1), m.group(2) or '/'
        escaped = '\\/' in slashes
        p = path.replace('\\/', '/') if escaped else path
        target = prefix + clean_path(p)
        if target == '':
            target = './'
        return target.replace('/', '\\/') if escaped else target
    return ABS.sub(sub, html)


def rewrite_action_hash(html, prefix):
    """Elementor lightbox links carry the image URL base64-encoded in e-action-hash."""
    def sub(m):
        raw = urllib.parse.unquote(m.group(1))
        mm = re.search(r'settings=([A-Za-z0-9+/=]+)', raw)
        if not mm:
            return m.group(0)
        try:
            data = json.loads(base64.b64decode(mm.group(1)))
        except Exception:
            return m.group(0)
        if 'url' in data:
            data['url'] = rewrite_urls(data['url'], prefix)
        enc = base64.b64encode(json.dumps(data, separators=(',', ':')).encode()).decode()
        return 'e-action-hash="' + urllib.parse.quote(raw.replace(mm.group(1), enc), safe='') + '"'
    return re.sub(r'e-action-hash="([^"]+)"', sub, html)


HEAD_JUNK = [
    r'<link[^>]+rel=["\'](?:https://api\.w\.org/|EditURI|wlwmanifest|shortlink|pingback|dns-prefetch)["\'][^>]*>\s*',
    r'<link[^>]+type=["\']application/(?:json|rss\+xml|json\+oembed|xml\+oembed|rsd\+xml)["\'][^>]*>\s*',
    r'<link[^>]+rel=["\']alternate["\'][^>]*>\s*',
    r'<script[^>]*>\s*window\._wpemojiSettings[\s\S]*?</script>\s*',
    r'<script[^>]*id=["\']wp-emoji-settings["\'][\s\S]*?</script>\s*',
    r'<script[^>]*src=["\'][^"\']*googletagmanager[^"\']*["\'][^>]*>\s*</script>\s*',
    r'<script[^>]*>[^<]*gtag\([\s\S]*?</script>\s*',
    r'<meta name=["\']generator["\'][^>]*>\s*',
    r'<link rel=["\']profile["\'][^>]*>\s*',
]


OLD_LOGO = re.compile(r'src="((?:\.\./)*)wp-content/uploads/2022/03/3-1\.jpg" class="attachment-large size-large" alt=""')


def swap_logo(html):
    """Old Calx logo (header, mobile header, footer) -> the rebranded one from tools/make_logo.py."""
    return OLD_LOGO.sub(r'src="\1assets/calx-renders-logo.png" class="attachment-large size-large calx-logo" alt="Calx Renders"', html)


def build_page(page_file):
    slug = slug_of(page_file)
    for bad, good in SLUG_FIX.items():
        slug = slug.replace(bad, good)
    depth = len([s for s in slug.split('/') if s])
    prefix = '../' * depth
    html = open(os.path.join(ARCH, 'pages', page_file), encoding='utf-8', errors='replace').read()

    for pat in HEAD_JUNK:
        html = re.sub(pat, '', html, flags=re.I)
    html = re.sub(r'\s(?:srcset|sizes)=(["\'])[^"\']*\1', '', html)
    html = rewrite_action_hash(html, prefix)
    html = rewrite_urls(html, prefix)
    html = swap_logo(html)
    html, recs = prune_images.prune_page(html, slug, MISSING)
    removals.extend(recs)

    # drop stylesheet links to per-page Elementor CSS that was never archived
    def keep_link(m):
        href = re.search(r'href=["\']([^"\']+)["\']', m.group(0))
        if href and not href.group(1).startswith(('http', '//', 'data:')):
            local = os.path.normpath(os.path.join(OUT, slug, href.group(1).split('?')[0]))
            if not os.path.exists(local):
                missing_links.add(href.group(1).split('?')[0].replace('../', ''))
                return ''
        return m.group(0)
    html = re.sub(r'<link[^>]+rel=["\']stylesheet["\'][^>]*>\s*', keep_link, html)

    html = html.replace('</head>', f'<link rel="stylesheet" href="{prefix}assets/calx-static.css">\n</head>', 1)
    html = html.replace('</body>', f'<script src="{prefix}assets/calx-static.js"></script>\n</body>', 1)

    dest = os.path.join(OUT, slug, 'index.html')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w', encoding='utf-8').write(html)
    return slug


def copy_tree(src, dst, pattern=None):
    for root, _, files in os.walk(src):
        for f in files:
            if pattern and not re.search(pattern, f):
                continue
            s = os.path.join(root, f)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)


def copy_assets():
    # 1. public plugin releases (same versions as the live site) fill the gaps
    el = os.path.join(VENDOR, 'elementor-3.6.7', 'assets')
    el_out = os.path.join(OUT, 'wp-content', 'plugins', 'elementor', 'assets')
    copy_tree(os.path.join(el, 'js'), os.path.join(el_out, 'js'),
              r'^(frontend(-modules)?\.min\.js|webpack\.runtime\.min\.js|[a-z0-9-]*\.?[0-9a-f]{20}\.bundle\.min\.js)$')
    copy_tree(os.path.join(el, 'css'), os.path.join(el_out, 'css'), r'^(frontend(-lite)?|widget-[a-z-]+)\.min\.css$')
    for lib in ['dialog', 'e-gallery', 'animations', 'swiper', 'waypoints', 'share-link', 'imagesloaded']:
        copy_tree(os.path.join(el, 'lib', lib), os.path.join(el_out, 'lib', lib))
    copy_tree(os.path.join(el, 'images'), os.path.join(el_out, 'images'), r'placeholder')
    ek = os.path.join(VENDOR, 'elementskit-lite-2.6.2')
    ek_out = os.path.join(OUT, 'wp-content', 'plugins', 'elementskit-lite')
    for sub in ['modules/elementskit-icon-pack/assets', 'widgets/init/assets', 'libs/framework/assets/js']:
        copy_tree(os.path.join(ek, sub), os.path.join(ek_out, sub))
    os.makedirs(os.path.join(OUT, 'wp-includes', 'js'), exist_ok=True)
    shutil.copy2(os.path.join(VENDOR, 'imagesloaded.min.js'), os.path.join(OUT, 'wp-includes', 'js', 'imagesloaded.min.js'))
    # 2. the archived files themselves (theme, Elementor Pro, generated CSS) on top
    copy_tree(os.path.join(ARCH, 'assets'), OUT)
    # 3. our shims
    copy_tree(STATIC, os.path.join(OUT, 'assets'))


def copy_images():
    for path in RECOVERED:
        if recovered(path):
            dest = os.path.join(OUT, path.lstrip('/'))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(os.path.join(ARCH, 'images', path.lstrip('/')), dest)
    return sorted('/' + p for p in MISSING)


def prune_css():
    for root, _, files in os.walk(OUT):
        for f in files:
            if f.endswith('.css'):
                path = os.path.join(root, f)
                text = open(path, encoding='utf-8', errors='replace').read()
                new, recs = prune_images.prune_css(text, os.path.relpath(path, OUT), MISSING)
                if recs:
                    open(path, 'w', encoding='utf-8').write(new)
                    removals.extend(recs)


def write_report(missing, slugs):
    used = {}
    for f in os.listdir(os.path.join(ARCH, 'pages')):
        html = open(os.path.join(ARCH, 'pages', f), errors='ignore').read().replace('\\/', '/')
        for path in missing:
            stem = os.path.splitext(os.path.basename(path))[0]
            if re.search(re.escape(stem) + r'(-\d+x\d+)?\.', html):
                used.setdefault(path, []).append('/' + slug_of(f).replace('restoration-detail%EF%BF%BC%EF%BF%BC', 'restoration-detail'))
    lines = ['# Images not recovered from the Wayback Machine', '',
             f'{len(missing)} images used by the site were never captured. The elements that showed them are',
             'currently taken off the site; IMAGE_AUDIT.md lists exactly what was removed from each page.', '',
             '**To restore an image:** save the real photo as `archive/images/<path below>` (exact name), then',
             'run `python3 tools/build.py`. Its gallery photo, image, case study or section comes back exactly',
             'where it was. Likely sources: the owners\' WordPress backup, the hosting account, phones/cameras,',
             'or the Calx Facebook page (names like `2xxxxxxxx_9xxxxxxxx_..._n.jpg` came from Facebook; see',
             'FACEBOOK_PHOTOS.md).', '',
             '| Path (save under `archive/images/`) | Used on |', '|---|---|']
    for p in sorted(missing):
        lines.append(f'| `{p.lstrip("/")}` | {", ".join(sorted(set(used.get(p, []))))} |')
    # keep the hand-maintained "## Stand-ins" section (owner photos standing in for originals)
    report = os.path.join(PROJECT, 'MISSING_IMAGES.md')
    old = open(report).read() if os.path.exists(report) else ''
    if '\n## Stand-ins' in old:
        lines += ['', old[old.index('\n## Stand-ins') + 1:].rstrip()]
    open(report, 'w').write('\n'.join(lines) + '\n')


def write_audit():
    """IMAGE_AUDIT.md (readable, page by page) and image-audit.json (every field) of all removals."""
    json.dump(removals, open(os.path.join(PROJECT, 'image-audit.json'), 'w'), indent=1, ensure_ascii=False)
    pages = {}
    for r in removals:
        pages.setdefault(r['page'], []).append(r)
    counts = {}
    for r in removals:
        counts[r['kind']] = counts.get(r['kind'], 0) + 1
    lines = ['# Image audit: what was taken off the site', '',
             'Generated by `tools/build.py`. The Wayback capture in `archive/pages/` is never changed, so this',
             'is a record, not the only copy: every element listed here comes back automatically, in its',
             'original place, once its photo is saved under `archive/images/` and the build is run again',
             '(see MISSING_IMAGES.md). `image-audit.json` has the same records with every field.', '',
             '**How to read it.** *Where* is the nearest heading or caption above the element on the page.',
             '*Id* is the Elementor element id (`data-id`) in the archived page. Gallery photo positions count',
             'from 1 in the original gallery order.', '', '## Summary', '', '| Removal | Count |', '|---|---|']
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        lines.append(f'| {k} | {v} |')
    for page in sorted(pages, key=lambda p: (p.count('/') > 1, p)):
        lines += ['', f'## {page}', '', '| What | Where | Id | Missing images |', '|---|---|---|---|']
        for r in pages[page]:
            what = r['kind']
            if 'kept' in r:
                what += f" ({r['kept']} of {r['photos']} kept; removed positions {', '.join(map(str, r.get('removed_positions', [])))})" \
                    if r.get('removed_positions') else f" ({r['kept']} of {r['photos']} kept)"
            elif 'photos' in r:
                what += f" ({r['photos']} photos)"
            where = r.get('label') or r.get('after') or r.get('rule') or ''
            if r.get('label') and r.get('after') and r['label'] != r['after']:
                where = f"{r['label']} (after: {r['after']})"
            imgs = '<br>'.join(f'`{os.path.basename(i)}`' for i in r.get('images', []))
            where = where.replace('|', '/').replace('\n', ' ')
            lines.append(f"| {what} | {where[:160]} | {r.get('data_id') or ''} | {imgs} |")
    open(os.path.join(PROJECT, 'IMAGE_AUDIT.md'), 'w').write('\n'.join(lines) + '\n')


missing_links = set()
removals = []

if __name__ == '__main__':
    # docs/CNAME holds the GitHub Pages custom domain: keep it across rebuilds
    cname_path = os.path.join(OUT, 'CNAME')
    cname = open(cname_path).read() if os.path.exists(cname_path) else None
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    if cname:
        open(cname_path, 'w').write(cname)
    copy_assets()
    prune_css()
    missing = copy_images()
    slugs = [build_page(f) for f in sorted(os.listdir(os.path.join(ARCH, 'pages')))]
    open(os.path.join(OUT, '.nojekyll'), 'w').close()
    write_report(missing, slugs)
    write_audit()
    print(f'{len(slugs)} pages built; {len(RECOVERED) - len(missing)} images recovered, '
          f'{len(missing)} missing; {len(removals)} removals recorded in IMAGE_AUDIT.md')
    print('per-page Elementor CSS not archived (links removed):', len(missing_links))
