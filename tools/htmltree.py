"""Minimal HTML element tree that keeps exact source offsets, so elements can be cut out
of a page without re-serialising (and so without changing) the rest of the markup."""
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param',
        'source', 'track', 'wbr'}


class Node:
    __slots__ = ('tag', 'attrs', 'start', 'end', 'children', 'parent')

    def __init__(self, tag, attrs, start, parent):
        self.tag, self.attrs, self.start, self.end = tag, dict(attrs), start, None
        self.children, self.parent = [], parent

    def cls(self):
        return self.attrs.get('class') or ''

    def has_class(self, c):
        return c in self.cls().split()

    def iter(self):
        yield self
        for ch in self.children:
            yield from ch.iter()

    def ancestors(self):
        n = self.parent
        while n is not None:
            yield n
            n = n.parent


class _Builder(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.text = text
        self.line_starts = [0]
        for i, ch in enumerate(text):
            if ch == '\n':
                self.line_starts.append(i + 1)
        self.root = Node('#root', [], 0, None)
        self.stack = [self.root]

    def _off(self):
        line, col = self.getpos()
        return self.line_starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        start = self._off()
        node = Node(tag, attrs, start, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag in VOID:
            node.end = start + len(self.get_starttag_text())
        else:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        start = self._off()
        node = Node(tag, attrs, start, self.stack[-1])
        node.end = start + len(self.get_starttag_text())
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        start = self._off()
        end = self.text.index('>', start) + 1
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                for n in self.stack[i:]:
                    if n.end is None:
                        n.end = end if n is self.stack[i] else start
                del self.stack[i:]
                return


def parse(text):
    b = _Builder(text)
    b.feed(text)
    b.close()
    for n in b.stack[1:]:
        n.end = len(text)
    b.root.end = len(text)
    return b.root


def cut(text, nodes):
    """Remove the given nodes' source spans (outermost only) from text."""
    spans = sorted({(n.start, n.end) for n in nodes})
    keep, out, pos = [], [], 0
    for s, e in spans:
        if keep and s < keep[-1][1]:
            continue  # nested inside a span already being removed
        keep.append((s, e))
    for s, e in keep:
        out.append(text[pos:s])
        pos = e
    out.append(text[pos:])
    return ''.join(out)
