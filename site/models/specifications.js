const locales = ['zh', 'en', 'ja'];
const root = document.documentElement;
const languagePicker = document.getElementById('language');
const languageButtons = [...languagePicker.querySelectorAll('[data-language]')];
const themeToggle = document.getElementById('theme-toggle');
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const labels = {
  zh: { lang: 'zh-CN', title: '离线模型规格 · 三语织', description: '三语织 Rime 方案使用的 Nova v1 GPT-2 与 Zenz v3.2 GGUF 模型规格、量化格式、文件大小及来源链接。', nav: '模型页面导航', picker: '网站语言', dark: '切换深色模式', light: '切换浅色模式' },
  en: { lang: 'en', title: 'Offline Model Specifications · Triweave', description: 'Specifications, quantization, file sizes, and source links for the Nova v1 GPT-2 and Zenz v3.2 GGUF models used by Triweave for Rime.', nav: 'Model page navigation', picker: 'Site language', dark: 'Switch to dark mode', light: 'Switch to light mode' },
  ja: { lang: 'ja', title: 'オフラインモデル仕様 · 三語織', description: '三語織の Rime 方案が使用する Nova v1 GPT-2 と Zenz v3.2 GGUF の仕様、量子化、ファイルサイズ、出典。', nav: 'モデルページのナビゲーション', picker: 'サイトの言語', dark: 'ダークモードに切り替え', light: 'ライトモードに切り替え' },
};
const restore = (key, allowed) => {
  try { const value = localStorage.getItem(`rime-${key}`); return allowed.includes(value) ? value : null; }
  catch { return null; }
};
const save = (key, value) => {
  try { localStorage.setItem(`rime-${key}`, value); } catch { /* Storage can be disabled. */ }
};
let language = restore('language', locales) || navigator.languages.map(tag => tag.split('-')[0]).find(tag => locales.includes(tag)) || 'zh';
let preferredTheme = restore('theme', ['light', 'dark']);
function applyTheme() {
  const dark = (preferredTheme || (systemTheme.matches ? 'dark' : 'light')) === 'dark';
  root.dataset.theme = dark ? 'dark' : 'light';
  themeToggle.setAttribute('aria-label', labels[language][dark ? 'light' : 'dark']);
  document.querySelector('meta[name="theme-color"]').content = dark ? '#191919' : '#fafafa';
}
function applyLanguage() {
  const copy = labels[language];
  const suffix = { zh: 'Zh', en: 'En', ja: 'Ja' }[language];
  const body = document.body;
  root.lang = copy.lang;
  document.title = body.dataset[`title${suffix}`] || copy.title;
  document.querySelector('meta[name="description"]').content = body.dataset[`desc${suffix}`] || copy.description;
  document.querySelector('nav').setAttribute('aria-label', copy.nav);
  languagePicker.setAttribute('aria-label', copy.picker);
  document.querySelectorAll('[data-locale]').forEach(node => { node.hidden = node.dataset.locale !== language; });
  languageButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.language === language)));
  applyTheme();
}
languageButtons.forEach(button => button.addEventListener('click', () => {
  language = button.dataset.language;
  save('language', language);
  applyLanguage();
}));
themeToggle.addEventListener('click', () => {
  preferredTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  save('theme', preferredTheme);
  applyTheme();
});
systemTheme.addEventListener('change', applyTheme);
applyLanguage();
languagePicker.closest('.header-tools').hidden = false;
