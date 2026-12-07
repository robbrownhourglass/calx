"""Remove page elements whose images were never recovered, and record exactly what was removed.

Called by build.py for every page. Nothing in archive/ is changed: when a missing image is
recovered (saved under archive/images/<same path>), the next build puts its element back.

What is removed (Elementor markup):
  * gallery photos that are missing; a gallery left with no photos goes, along with the heading
    directly above it (the case study's title)
  * image widgets, before/after comparisons and testimonial photos that are missing
  * missing photos in section background slideshows
  * columns left with nothing in them, and sections left with no images (see SECTION_POLICY)
"""
import html as htmllib
import json
import re

import htmltree

IMG_RE = re.compile(r'wp-content/uploads/[^"\'\s)&?<>\\]+?\.(?:jpe?g|png|gif|webp)', re.I)
ELEM = 'data-element_type'

# 'all'  : remove every section that had images and is left with none
# 'light': as 'all', but keep a section if it still carries real text (more than LIGHT_WORDS
#          words outside headings and image-box titles); only its images are removed
SECTION_POLICY = 'light'
LIGHT_WORDS = 40
TITLE_WORDS = 15   # a caption box this short counts as a title, removed with its image


def image_refs(text):
    return set(IMG_RE.findall(text.replace('\\/', '/')))


def plain(text):
    text = re.sub(r'<(style|script)[\s\S]*?</\1>', ' ', text)
    return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', text))).strip()


def widget_type(n):
    return n.attrs.get('data-widget_type', '')


class Page:
    def __init__(self, text, slug, missing):
        self.text, self.slug, self.missing = text, slug, missing
        self.root = htmltree.parse(text)
        self.cut = set()            # ids of nodes to remove
        self.edits = {}             # node id -> replacement start tag
        self.records = []
        self.kept = []              # sections kept for their text
        self.nodes = {id(n): n for n in self.root.iter()}
        self.order = [n for n in self.root.iter()]
        self.index = {id(n): i for i, n in enumerate(self.order)}

    # ---- helpers -------------------------------------------------------------------------
    def span(self, n):
        return self.text[n.start:n.end]

    def start_tag(self, n):
        return self.text[n.start:self.text.index('>', n.start) + 1]

    def removed(self, n):
        return id(n) in self.cut or any(id(a) in self.cut for a in n.ancestors())

    def context(self, n):
        """The nearest heading / image-box title before this element, to say where it was."""
        for m in reversed(self.order[:self.index[id(n)]]):
            wt = widget_type(m)
            if wt.startswith(('heading.', 'image-box.')) and not self.contains(m, n):
                t = plain(self.span(m))
                if t:
                    return t[:120]
        return ''

    @staticmethod
    def contains(a, b):
        return a.start <= b.start and b.end <= a.end

    def label(self, n):
        for m in n.iter():
            if widget_type(m).startswith(('heading.', 'image-box.')):
                t = plain(self.span(m))
                if t:
                    return t[:120]
        return ''

    def remaining_images(self, n):
        """Images still shown inside n once the planned removals are applied."""
        found = set()
        for m in n.iter():
            if self.removed(m):
                continue
            if m.tag == 'img' or m.has_class('e-gallery-image') or 'background_slideshow_gallery' in (m.attrs.get('data-settings') or ''):
                tag = self.edits.get(id(m)) or self.start_tag(m)
                found |= image_refs(tag) - self.missing
        return found

    def remaining_widgets(self, n):
        return [m for m in n.iter() if m.attrs.get(ELEM) == 'widget' and not self.removed(m)]

    def record(self, kind, n, images, **extra):
        r = {'page': '/' + self.slug, 'kind': kind, 'element': n.attrs.get(ELEM) or n.tag,
             'widget': widget_type(n) or None, 'data_id': n.attrs.get('data-id'),
             'label': self.label(n) or None, 'after': self.context(n) or None,
             'images': sorted(images), '_pos': n.start}
        r.update(extra)
        self.records.append(r)

    def drop(self, n, kind, images=(), **extra):
        if not self.removed(n):
            self.cut.add(id(n))
            self.record(kind, n, images, **extra)

    # ---- passes --------------------------------------------------------------------------
    def run(self):
        widgets = [n for n in self.order if n.attrs.get(ELEM) == 'widget']
        original = {id(n): image_refs(self.span(n)) for n in self.order if n.attrs.get(ELEM)}

        for w in widgets:
            wt, refs = widget_type(w), original[id(w)]
            miss = refs & self.missing
            if not miss:
                continue
            if wt.startswith('gallery.'):
                items = [m for m in w.iter() if m.tag == 'a' and m.has_class('e-gallery-item')]
                gone = [(i, m) for i, m in enumerate(items) if image_refs(self.span(m)) & self.missing]
                if len(gone) == len(items):
                    self.drop(w, 'gallery (all photos missing)', miss, photos=len(items))
                    prev = self.prev_widget(w)
                    if prev is not None and widget_type(prev).startswith('heading.'):
                        self.drop(prev, 'case-study heading (its gallery had no photos)')
                else:
                    for i, m in gone:
                        self.cut.add(id(m))
                    self.record('gallery photos', w, miss, photos=len(items), kept=len(items) - len(gone),
                                removed_positions=[i + 1 for i, _ in gone])
            elif wt.startswith('elementskit-testimonial.'):
                for m in w.iter():
                    if m.has_class('elementskit-commentor-image') and image_refs(self.span(m)) & self.missing:
                        self.cut.add(id(m))
                self.record('testimonial photo', w, miss)
            elif wt.startswith(('image.', 'elementskit-image-comparison.')) or not (refs - self.missing):
                self.drop(w, 'image' if wt.startswith('image.') else wt.split('.')[0], miss)
            else:
                for m in w.iter():
                    if m.tag == 'img' and image_refs(self.start_tag(m)) & self.missing:
                        self.cut.add(id(m))
                self.record('images inside ' + wt, w, miss)

        for n in self.order:  # background slideshows
            s = n.attrs.get('data-settings') or ''
            if 'background_slideshow_gallery' not in s:
                continue
            data = json.loads(s)
            gal = data.get('background_slideshow_gallery') or []
            keep = [g for g in gal if not (image_refs(g.get('url', '')) & self.missing)]
            if len(keep) == len(gal):
                continue
            data['background_slideshow_gallery'] = keep
            if not keep:
                data.pop('background_background', None)
            tag = self.start_tag(n)
            new = htmllib.escape(json.dumps(data, separators=(',', ':')).replace('/', '\\/'), quote=True)
            self.edits[id(n)] = re.sub(r'data-settings="[^"]*"', lambda _: f'data-settings="{new}"', tag, count=1)
            self.record('background slideshow photos', n,
                        {p for g in gal for p in image_refs(g.get('url', ''))} & self.missing,
                        photos=len(gal), kept=len(keep))

        # empty columns, then sections with no images left (innermost first)
        for n in reversed(self.order):
            et = n.attrs.get(ELEM)
            if et not in ('column', 'section') or self.removed(n):
                continue
            had = original[id(n)]
            if not (had & self.missing):
                continue
            if et == 'column':
                if not self.remaining_widgets(n):
                    self.drop(n, 'empty column')
                continue
            if self.remaining_images(n):
                continue
            text = ' '.join(plain(self.span(m)) for m in self.remaining_widgets(n)
                            if not widget_type(m).startswith(('heading.', 'image-box.', 'spacer.', 'divider.')))
            words = len(text.split())
            if not self.remaining_widgets(n) or SECTION_POLICY == 'all' or words <= LIGHT_WORDS:
                self.drop(n, 'section (no images left)', had & self.missing, text_words=words)
                prev = self.prev_element(n)
                # a caption in its own section directly above, when the removed section has no title
                if (prev is not None and prev.attrs.get(ELEM) == 'section' and not original[id(prev)]
                        and self.title_only(prev) and not self.label(n)):
                    self.drop(prev, 'title section above a removed section')
            elif not any(self.contains(n, k) for k in self.kept):
                self.kept.append(n)
                self.record('section kept for its text (its images were removed)', n, had & self.missing,
                            text_words=words)
        return self

    def title_only(self, n):
        """True if what is left in n is only a title: headings, spacers, dividers, short captions."""
        ws = self.remaining_widgets(n)
        if not ws:
            return False
        for w in ws:
            wt = widget_type(w)
            if wt.startswith(('heading.', 'spacer.', 'divider.')):
                continue
            if wt.startswith('image-box.') and len(plain(self.span(w)).split()) <= TITLE_WORDS:
                continue
            return False
        return True

    def prev_element(self, n):
        sib = [c for c in n.parent.children if c.attrs.get(ELEM)]
        i = sib.index(n)
        return sib[i - 1] if i > 0 else None

    def prev_widget(self, w):
        sib = [c for c in w.parent.children if c.attrs.get(ELEM)]
        i = sib.index(w)
        return sib[i - 1] if i > 0 else None

    def output(self):
        reps = [(self.nodes[i].start, self.nodes[i].end, '') for i in self.cut
                if not any(id(a) in self.cut for a in self.nodes[i].ancestors())]
        for i, tag in self.edits.items():
            n = self.nodes[i]
            if not self.removed(n):
                reps.append((n.start, n.start + len(self.start_tag(n)), tag))
        out, pos = [], 0
        for s, e, new in sorted(reps):
            out.append(self.text[pos:s])
            out.append(new)
            pos = e
        out.append(self.text[pos:])
        return ''.join(out)


def prune_page(text, slug, missing):
    p = Page(text, slug, missing).run()
    recs = sorted(p.records, key=lambda r: r.pop('_pos'))
    return p.output(), recs


def prune_css(text, path, missing):
    """Drop background-image declarations that point at missing images."""
    records = []

    def sub(m):
        refs = image_refs(m.group(0)) & missing
        if refs:
            records.append({'page': path, 'kind': 'CSS background image', 'images': sorted(refs),
                            'rule': text[text.rfind('}', 0, m.start()) + 1:m.start()].strip()[-200:]})
            return 'background-image:none'
        return m.group(0)
    return re.sub(r'background-image\s*:\s*url\([^)]*\)', sub, text), records
