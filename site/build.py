from html import escape
from pathlib import Path
import shutil
import sys

import markdown

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
DOCS = [ROOT / 'README.md', *(ROOT / 'documents' / name for name in (
    'sbzr_encoding_rules.md', 'sbzr_advanced_usage_guide.md',
    'jaroomaji_usage_guide.md', 'sbzr_model_guide.md',
)), ROOT / 'windows' / 'README.md']


def page(title, content, css):
    return f'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 三语织</title><style>{css}</style>
<main class="shell section"><p><a href="../">三语织首页</a> · <a href="./">文档目录</a></p>{content}</main></html>
'''


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    for source in SITE.iterdir():
        if source.suffix in {'.html', '.js', '.css', '.svg'} or source.name == '.nojekyll':
            shutil.copy2(source, output / source.name)
    models = output / 'models'
    models.mkdir()
    for source in (SITE / 'models').iterdir():
        if source.suffix in {'.html', '.js', '.css'}:
            shutil.copy2(source, models / source.name)
    docs = output / 'docs'
    docs.mkdir()
    css = (SITE / 'style.css').read_text() + '\nmain{max-width:82ch;overflow-wrap:anywhere}pre{overflow:auto}table{display:block;overflow:auto}main a{text-decoration:underline}'
    links = []
    for source in DOCS:
        relative = source.relative_to(ROOT)
        slug = '-'.join(relative.with_suffix('').parts).lower() + '.html'
        text = source.read_text(encoding='utf-8')
        title = text.splitlines()[0].lstrip('# ').strip()
        origin = f'https://github.com/iamcheyan/rime/blob/main/{relative.as_posix()}'
        renderer = markdown.Markdown(extensions=['extra'])
        from urllib.parse import urljoin
        from xml.etree import ElementTree
        from markdown.treeprocessors import Treeprocessor

        class ResolveLinks(Treeprocessor):
            def run(self, tree: ElementTree.Element):
                for element in tree.iter():
                    for attr in ('href', 'src'):
                        link = element.get(attr)
                        if link and not link.startswith('#'):
                            element.set(attr, urljoin(origin, link))

        renderer.treeprocessors.register(ResolveLinks(renderer), 'source-links', 1)
        content = renderer.convert(text)
        (docs / slug).write_text(page(title, content, css), encoding='utf-8')
        links.append(f'<li><a href="{slug}">{escape(title)}</a></li>')
    (docs / 'index.html').write_text(page('文档', '<h1>项目文档</h1><ul>' + ''.join(links) + '</ul>', css), encoding='utf-8')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
