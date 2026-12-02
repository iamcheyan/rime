"""Check local links and fragments in the generated Pages artifact."""
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.anchors = set()
        self.links = []
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if not value:
                continue
            if key == 'id' or (tag == 'a' and key == 'name'):
                self.anchors.add(value)
            if key in ('href', 'src'):
                self.links.append(value)


def check(root):
    pages = {path: Page(path) for path in root.rglob('*.html')}
    if root / 'index.html' not in pages:
        raise SystemExit('Missing site index.html')
    errors = []
    for source, page in pages.items():
        for link in page.links:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                if parts.scheme == 'file':
                    errors.append((source, link))
                continue
            path = unquote(parts.path)
            if path.startswith('/'):
                target = (root / path.lstrip('/')).resolve()
            elif path:
                target = (source.parent / path).resolve()
            else:
                target = source
            if target.is_dir():
                target /= 'index.html'
            if not target.is_relative_to(root) or not target.is_file():
                errors.append((source, link))
            elif parts.fragment and target in pages and unquote(parts.fragment) not in pages[target].anchors:
                errors.append((source, link))
    if errors:
        raise SystemExit('\n'.join(f'{source.relative_to(root)}: {link}' for source, link in errors))
    print(f'Local links and fragments checked across {len(pages)} pages')


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve())
