import { readFile, writeFile } from 'node:fs/promises';
import { labels, guides } from './guide-copy.js';
import chinese from './chinese-data.js';
import japanese from './japanese-data.js';

const upstream = 'https://github.com/iamcheyan/rime/blob';
const exampleRevision = '887e3d5bf85aa0320cd6b633cb1534ad59e99887';
const langs = ['zh', 'en', 'ja'];
const version = 14;
const guideVersion = 16;
const check = process.argv.includes('--check');
const esc = (s) => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const local = (value, i) => Array.isArray(value) ? value[i] : value;
const variant = (get) => langs.map((lang, i) => `<span data-locale="${lang}"${i ? ' hidden' : ''}>${esc(get(lang, i))}</span>`).join('');
const code = value => `<kbd>${esc(value)}</kbd>`;
const text = (value, language) => `<span lang="${language}">${esc(value)}</span>`;
const sourceLink = (source, i, ref = exampleRevision) => {
  if (!/^(?:documents|docs|experiments|scripts|resource|sbzr\.chrome\.extension)\/[\p{L}\p{N}_./-]+$/u.test(source.path) || source.path.includes('..')) throw Error(`Bad source: ${source.path}`);
  if (source.revision !== undefined) {
    if (!/^[0-9a-f]{40}$/.test(source.revision)) throw Error(`Bad source revision: ${source.revision}`);
    ref = source.revision;
  }
  const urlPath = source.path.split('/').map(encodeURIComponent).join('/');
  return `<a href="${upstream}/${ref}/${urlPath}">${esc(local(source.label, i))} ↗</a>`;
};
function renderSection(section, exerciseLang) {
  const field = (label, html) => `<div><dt>${variant(lang => labels[lang][label])}</dt><dd>${html}</dd></div>`;
  const fieldsFor = row => {
    const fields = [];
    if (section.kind === 'context' && row.before && row.after) {
      const result = word => `<span lang="${exerciseLang}">${esc(row.prefix)}<strong>${esc(word)}</strong></span>`;
      fields.push(field('replayOff', result(row.before)), field('replayOn', result(row.after)));
      fields.push(field('prefixKeys', code(row.prefixKeys)), field(section.keyLabel ?? 'keys', code(row.keys)));
      return fields.join('');
    }
    if (section.kind === 'context') {
      fields.push(field('prefix', text(row.prefix, exerciseLang)));
      if (row.prefixKeys) fields.push(field('prefixKeys', code(row.prefixKeys)));
    }
    fields.push(field(section.keyLabel ?? (section.kind === 'context' ? 'reading' : 'keys'), code(row.keys)));
    if (section.kind === 'comparison') {
      const [left, right] = section.columnLabels || ['off', 'on'];
      fields.push(field(left, text(row.before, exerciseLang)), field(right, text(row.after, exerciseLang)));
    }
    else fields.push(field('target', text(row.target, exerciseLang)));
    if (row.sentence) {
      const end = row.prefix?.length ?? 0;
      const marked = row.prefix && row.sentence.startsWith(row.prefix + row.target);
      const sentence = marked
        ? `<span lang="${exerciseLang}">${esc(row.prefix)}<strong>${esc(row.target)}</strong>${esc(row.sentence.slice(end + row.target.length))}</span>`
        : text(row.sentence, exerciseLang);
      fields.push(field('reference', sentence));
    }
    return fields.join('');
  };
  return `
<section id="${section.id}" class="guide-section" aria-labelledby="${section.id}-title">
  <h2 id="${section.id}-title">${variant((_, i) => section.title[i])}</h2>
  <p class="guide-muted">${variant((_, i) => section.note[i])}</p>
  <ol class="exercise-list">
    ${section.rows.map(row => `<li class="exercise" data-kind="${section.kind}"><dl>${fieldsFor(row)}</dl>${row.note ? `<p class="exercise-note">${variant((_, i) => local(row.note, i))}</p>` : ''}</li>`).join('\n    ')}
  </ol>
  <p class="exercise-sources"><strong>${variant(lang => labels[lang].sources)}:</strong> ${langs.map((lang, i) => `<span data-locale="${lang}"${i ? ' hidden' : ''}>${section.sources.map(s => sourceLink(s, i)).join(' · ')}</span>`).join('')}</p>
  <p class="exercise-sources"><a href="#practice-pad">${variant(lang => labels[lang].try)}</a></p>
</section>`;
}

function siteHeader(which) {
  const current = which === 'chinese' ? 'chinese' : 'japanese';
  const items = [
    ['../', 'home', '首页', 'Home', 'ホーム'],
    ['./chinese.html', 'chinese', '中文', 'Chinese', '中国語'],
    ['./japanese.html', 'japanese', '日语', 'Japanese', '日本語'],
    ['./how-it-works.html', 'how', '工作原理', 'How it works', '仕組み'],
    ['./usage.html', 'usage', '安装与用法', 'Setup & usage', '導入と使い方'],
    ['./specifications.html', 'specs', '模型规格', 'Specifications', '仕様'],
    ['./model-science.html', 'science', '模型科普', 'Model science', 'モデル科学'],
    ['./testing.html', 'testing', '交互测试', 'Interactive test', '対話テスト'],
  ];
  const links = items.map(([href, key, zh, en, ja]) => {
    const active = key === current ? ' aria-current="page"' : '';
    return `      <a href="${href}"${active}><span data-locale="zh">${zh}</span><span data-locale="en" hidden>${en}</span><span data-locale="ja" hidden>${ja}</span></a>`;
  }).join('\n');
  return `  <header class="shell header site-header">
    <a class="brand" href="../"><img src="../mark.svg?v=7" alt="" width="34" height="34"><span class="brand-name">三语织</span></a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="菜单">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
    </button>
    <nav class="site-nav" id="site-nav" aria-label="站点导航">
${links}
    </nav>
    <div class="header-tools" hidden>
      <div class="language-picker" id="language" role="group" aria-label="网站语言">
        <button class="lang-trigger" type="button" aria-expanded="false" aria-haspopup="true">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18a15 15 0 0 1 0-18Z"/></svg>
          <span class="lang-code">ZH</span>
          <svg class="chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
        </button>
        <div class="lang-menu">
          <button class="control" type="button" data-language="zh" aria-pressed="true" lang="zh-CN">中文</button>
          <button class="control" type="button" data-language="ja" aria-pressed="false" lang="ja">日本語</button>
          <button class="control" type="button" data-language="en" aria-pressed="false" lang="en" aria-label="English">EN</button>
        </div>
      </div>
      <button class="theme-toggle" id="theme-toggle" type="button" aria-label="${labels.zh.dark}">
        <svg class="theme-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 15.5A8.6 8.6 0 0 1 8.5 4 8.6 8.6 0 1 0 20 15.5Z"/></svg>
        <svg class="theme-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/></svg>
      </button>
    </div>
  </header>`;
}

function render(which, data) {
  const guide = guides[which];
  const leadExample = data.sections.find(section => section.id === 'chinese-model-ab');
  const remainingSections = data.sections.filter(section => section !== leadExample);
  const windowsLink = ['Windows 小狼毫：安装与模型支持 ↗', 'Windows Weasel setup and model support ↗', 'Windows 小狼毫の導入とモデル対応 ↗'];
  const shortcut = guide.shortcut.map(code).join(' + ');
  const guideAttr = (key) => `data-guide-label="${key}" aria-label="${esc(labels.zh[key])}"`;
  const textFor = key => variant(lang => labels[lang][key]);
  return `<!doctype html>
<!-- Generated by node models/build.mjs; edit its data, not this page. -->
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="${esc(guide.intro[0])}">
  <meta name="theme-color" content="#fafafa">
  <link rel="canonical" href="https://rime.iamcheyan.com/models/${which}.html">
  <link rel="icon" href="../mark.svg?v=7" type="image/svg+xml">
  <link rel="stylesheet" href="../style.css?v=${version}">
  <link rel="stylesheet" href="./guide.css?v=${version}">
  <script src="../custom-scrollbars.js?v=1" defer></script>
  <script src="../nav.js?v=3" defer></script>
  <script type="module" src="./guide.js?v=${guideVersion}"></script>
  <title>${esc(guide.title[0])} · 三语织</title>
</head>
<body data-guide="${which}">
  <a class="skip" href="#main" data-guide-skip>${textFor('skip')}</a>
${siteHeader(which)}
  <main class="guide shell" id="main">
    <header class="guide-lead"><p class="index">${textFor('eyebrow')} / ${esc(guide.scheme)}</p><h1>${variant((_, i) => guide.title[i])}</h1><p class="guide-muted">${variant((_, i) => guide.intro[i])}</p></header>
${leadExample ? renderSection(leadExample, guide.lang) : ''}
    <section class="guide-section guide-setup" aria-labelledby="steps-title">
      <h2 id="steps-title">${textFor('how')}</h2>
      <p class="guide-shortcut">${shortcut}</p>
      <ol>${guide.steps.map(step => `<li>${variant((_, i) => step[i])}</li>`).join('')}</ol>
      <p class="exercise-sources">${langs.map((lang, i) => `<span data-locale="${lang}"${i ? ' hidden' : ''}>${sourceLink({label: labels[lang].install, path: guide.install}, i, 'main')}</span>`).join('')}</p>
      <p class="exercise-sources"><a href="./specifications.html#windows">${variant((_, i) => windowsLink[i])}</a></p>
    </section>
    <section class="guide-section guide-pad" aria-labelledby="practice-label">
      <h2 id="practice-label"><label for="practice-pad">${textFor('pad')}</label></h2>
      <p id="practice-hint" class="guide-muted">${textFor('padHint')}</p>
      <textarea id="practice-pad" class="practice-pad" rows="3" spellcheck="false" autocomplete="off" autocapitalize="off" aria-describedby="practice-hint"></textarea>
      <button class="control practice-clear" type="button" id="practice-clear" hidden>${textFor('reset')}</button>
    </section>
    <nav class="guide-toc" ${guideAttr('topics')}><strong>${textFor('topics')}</strong><ul>${data.sections.map(section => `<li><a href="#${section.id}">${variant((_, i) => section.title[i])}</a></li>`).join('')}</ul></nav>
${remainingSections.map(section => renderSection(section, guide.lang)).join('\n').trimStart()}
  </main>
  <footer class="shell site-footer"><a href="../#models">← ${textFor('back')}</a></footer>
</body>
</html>
`;
}
for (const [which, data] of Object.entries({chinese, japanese})) {
  const ids = new Set();
  for (const section of data.sections) {
    if (!/^[a-z][a-z0-9-]*$/.test(section.id) || ids.has(section.id) || !section.rows.length || !section.sources.length) throw Error(`Invalid section ${section.id}`);
    ids.add(section.id);
    if (!['comparison','context','practice'].includes(section.kind)) throw Error(`Invalid exercise kind ${section.kind}`);
    for (const row of section.rows) {
      if (!row.keys || !row.target || (section.kind === 'context' && (!row.prefix || !row.prefixKeys)) || (section.kind === 'comparison' && (!row.before || !row.after))) throw Error(`Incomplete row in ${section.id}: ${JSON.stringify(row)}`);
      if (section.kind === 'context' && (row.before !== undefined || row.after !== undefined)) {
        if (!row.before || !row.after || !row.sentence?.startsWith(row.prefix + row.target)) throw Error(`Incomplete contextual comparison in ${section.id}`);
      }
    }
  }
  const out = new URL(`./${which}.html`, import.meta.url);
  const html = render(which, data);
  if (html !== await readFile(out, 'utf8').catch(error => {
    if (error.code !== 'ENOENT') throw error;
    return null;
  })) {
    if (check) throw Error(`Stale page: ${which}.html`);
    await writeFile(out, html);
  }
  console.log(`${which}.html: ${data.sections.length} sections, ${data.sections.reduce((n, s) => n + s.rows.length, 0)} exercises`);
}
