from html import escape
from pathlib import Path
import shutil
import sys
from urllib.parse import unquote, urljoin, urlsplit

import markdown
from markdown.extensions.toc import TocExtension, slugify_unicode
from markdown.treeprocessors import Treeprocessor

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
GROUPS = {
    '安装与参考': ('README.md', 'windows/README.md'),
    '编码与输入': ('documents/sbzr_encoding_rules.md', 'documents/sbzr_advanced_usage_guide.md',
                  'documents/jaroomaji_usage_guide.md'),
    '离线模型': ('documents/sbzr_model_guide.md',),
}
GITHUB = 'https://github.com/iamcheyan/rime'
DOCS = {Path(name): '-'.join(Path(name).with_suffix('').parts).lower() + '.html'
        for group in GROUPS.values() for name in group}


class ResolveLinks(Treeprocessor):
    def __init__(self, renderer, source):
        super().__init__(renderer)
        self.source = source

    def run(self, tree):
        for element in tree.iter():
            for attr in ('href', 'src'):
                value = element.get(attr)
                if not value or value.startswith('#'):
                    continue
                parts = urlsplit(value)
                if parts.scheme or parts.netloc or parts.path.startswith('/'):
                    if parts.scheme not in ('', 'http', 'https', 'mailto'):
                        raise ValueError(f'{self.source}: unsupported link {value}')
                    continue
                target = (ROOT / self.source.parent / unquote(parts.path)).resolve().relative_to(ROOT)
                if target in DOCS:
                    link = parts._replace(path=DOCS[target]).geturl()
                else:
                    link = urljoin(f'{GITHUB}/blob/main/{self.source.as_posix()}', value)
                element.set(attr, link)


def page(title, content, css, *, source=None):
    trail = ' · <a href="./">文档目录</a>' if source else ''
    view_source = f'<p><a href="{GITHUB}/blob/main/{source.as_posix()}">查看 Markdown 原文 ↗</a></p>' if source else ''
    lang = 'en' if source == Path('windows/README.md') else 'zh-CN'
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 三语织</title><style>{css}</style></head>
<body><main class="shell section"><nav lang="zh-CN" aria-label="文档导航"><a href="../">三语织首页</a>{trail}</nav>{content}{view_source}</main></body></html>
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
    css = (SITE / 'style.css').read_text(encoding='utf-8') + '\nmain{max-width:82ch;overflow-wrap:anywhere}pre{overflow:auto}table{display:block;overflow:auto}main a{text-decoration:underline}'
    titles = {}
    for source, slug in DOCS.items():
        text = (ROOT / source).read_text(encoding='utf-8')
        title = text.splitlines()[0].lstrip('# ').strip()
        titles[source] = title
        renderer = markdown.Markdown(extensions=['extra', TocExtension(slugify=slugify_unicode)])
        renderer.treeprocessors.register(ResolveLinks(renderer, source), 'source-links', 1)
        content = renderer.convert(text)
        (docs / slug).write_text(page(title, content, css, source=source), encoding='utf-8')
    sections = ['<h1>项目文档</h1><p><a href="../models/usage.html">按平台安装与使用 →</a></p>']
    for heading, names in GROUPS.items():
        links = [f'<li><a href="{DOCS[Path(name)]}">{escape(titles[Path(name)])}</a></li>' for name in names]
        sections.append(f'<h2>{heading}</h2><ul>{"".join(links)}</ul>')
    (docs / 'index.html').write_text(page('项目文档', ''.join(sections), css), encoding='utf-8')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
