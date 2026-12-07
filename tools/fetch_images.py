"""Recover the images referenced by the archived WordPress pages.

For every image the pages use, try (in order):
  1. the WordPress upload itself, as captured by the Wayback Machine;
  2. the same file from the older (2021-22) RapidWeaver version of the site, matched by filename;
otherwise it is recorded as missing.

Recovered files go to archive/images/<original wp path>. Results go to archive/images.json.
Usage: python3 tools/fetch_images.py
"""
import json, os, re, time, urllib.error, urllib.parse, urllib.request

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = os.path.join(PROJECT, 'archive')
OUT = os.path.join(ARCH, 'images')
HOST = re.compile(r'https?:(?:\\?/){2}(?:www\.)?calxrestoration\.com')
IMG = re.compile(r'\.(jpe?g|png|gif|webp|svg)$', re.I)
SIZE = re.compile(r'-\d+x\d+(?=\.[a-zA-Z]+$)')


def page_image_refs():
    refs = set()
    for f in os.listdir(os.path.join(ARCH, 'pages')):
        html = open(os.path.join(ARCH, 'pages', f), errors='ignore').read().replace('\\/', '/')
        for m in re.findall(r'(?:https?:)?//(?:www\.)?calxrestoration\.com(/wp-content/uploads/[^"\'\s)>,&]+)', html):
            m = m.split('?')[0]
            if IMG.search(m):
                refs.add(urllib.parse.unquote(m))
    return refs


def canonical_map(refs):
    """Map every referenced path (incl. -300x200 size variants) to the full-size file path."""
    full = {r for r in refs if not SIZE.search(r) or '/elementor/thumbs/' in r}
    cmap = {}
    for r in refs:
        if r in full:
            cmap[r] = r
            continue
        base = SIZE.sub('', r)
        root, ext = os.path.splitext(base)
        scaled = root + '-scaled' + ext
        if base in full:
            cmap[r] = base
        elif scaled in full:
            cmap[r] = scaled
        else:
            cmap[r] = base  # only variants were referenced; treat stripped name as the original
    return cmap


def key(name):
    name = os.path.basename(name).lower()
    name = SIZE.sub('', name)
    name = re.sub(r'-scaled(?=\.)', '', name)
    return re.sub(r'[^a-z0-9]', '', os.path.splitext(name)[0])


def ext_of(p):
    e = os.path.splitext(p)[1].lower()
    return '.jpg' if e == '.jpeg' else e


def wayback_index():
    direct, old = {}, {}
    # lr_cdx.json = limerestoration.com, the company's sister domain (mirrored the old site)
    for f in ['cdx.json', 'cdx_all.json', 'up_calxrestoration.com.json', 'lr_cdx.json']:
        if not os.path.exists(os.path.join(ARCH, f)):
            continue
        for row in json.load(open(os.path.join(ARCH, f)))[1:]:
            t, u, mime, st = row[:4]
            if st != '200' or not mime.startswith('image'):
                continue
            path = urllib.parse.unquote(HOST.sub('', u).split('?')[0])
            if path.startswith('/wp-content/uploads/'):
                direct.setdefault(path, (t, u))
            else:
                old.setdefault(key(path), (t, u))
                old.setdefault(key(path) + ext_of(path), (t, u))  # same-extension match wins
    return direct, old


def download(ts, url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return True
    wb = f'https://web.archive.org/web/{ts}id_/{url}'
    for attempt in range(6):
        try:
            req = urllib.request.Request(wb, headers={'User-Agent': 'Mozilla/5.0 (archive-restore)'})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                ctype = r.headers.get('Content-Type', '')
            if not ctype.startswith('image') and not data[:4] in (b'\xff\xd8\xff\xe0', b'\x89PNG'):
                if b'<html' in data[:500].lower():
                    return False
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, 'wb').write(data)
            time.sleep(1.2)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            time.sleep(8 * (attempt + 1))
        except Exception:
            time.sleep(8 * (attempt + 1))
    return False


def main():
    refs = page_image_refs()
    cmap = canonical_map(refs)
    direct, old = wayback_index()
    results = {}
    for path in sorted(set(cmap.values())):
        dest = os.path.join(OUT, path.lstrip('/'))
        src = None
        if path in direct and download(*direct[path], dest):
            src = {'from': 'wordpress-capture', 'url': direct[path][1], 'ts': direct[path][0]}
        elif (k := key(path) + ext_of(path) if key(path) + ext_of(path) in old else key(path)) in old \
                and download(*old[k], dest):
            src = {'from': 'old-site-capture', 'url': old[k][1], 'ts': old[k][0]}
        else:
            # WordPress appends -1, -2 when a filename is uploaded twice; these are almost always
            # the same photo, so fall back to the old-site file without that suffix.
            stem = re.sub(r'-\d$', '', re.sub(r'-scaled$', '', os.path.splitext(os.path.basename(path))[0]))
            k = re.sub(r'[^a-z0-9]', '', stem.lower())
            if k != key(path) and k in old and download(*old[k], dest):
                src = {'from': 'old-site-capture (WordPress -N duplicate; likely same photo)',
                       'url': old[k][1], 'ts': old[k][0]}
        results[path] = src
        print('OK ' if src else '-- ', src['from'] if src else 'missing', path, flush=True)
    json.dump({'canonical': cmap, 'images': results}, open(os.path.join(ARCH, 'images.json'), 'w'), indent=1)
    got = sum(1 for v in results.values() if v)
    print(f'\n{got}/{len(results)} images recovered, {len(results) - got} missing')


if __name__ == '__main__':
    main()
