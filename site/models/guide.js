import { labels, guides } from './guide-copy.js?v=15';

const root = document.documentElement;
const languages = ['zh', 'en', 'ja'];
const media = matchMedia('(prefers-color-scheme: dark)');
const toggle = document.getElementById('theme-toggle');
const pad = document.getElementById('practice-pad');
const clear = document.getElementById('practice-clear');
const buttons = [...document.querySelectorAll('[data-language]')];
const guide = guides[document.body.dataset.guide];
const get = (name, allowed) => {
  try {
    const value = localStorage.getItem(`rime-${name}`);
    return allowed.includes(value) ? value : null;
  } catch { return null; }
};
const set = (name, value) => {
  try { localStorage.setItem(`rime-${name}`, value); } catch { /* Storage can be disabled. */ }
};
let language = get('language', languages) || navigator.languages.map(tag => tag.split('-')[0]).find(tag => languages.includes(tag)) || 'zh';
let preferredTheme = get('theme', ['light', 'dark']);

function applyTheme() {
  const dark = (preferredTheme || (media.matches ? 'dark' : 'light')) === 'dark';
  root.dataset.theme = dark ? 'dark' : 'light';
  toggle.setAttribute('aria-label', labels[language][dark ? 'light' : 'dark']);
  document.querySelector('meta[name="theme-color"]').content = dark ? '#191919' : '#fafafa';
}
function applyLanguage() {
  const i = languages.indexOf(language);
  const copy = labels[language];
  root.lang = copy.lang;
  document.title = `${guide.title[i]} · ${copy.brand}`;
  document.querySelector('meta[name="description"]').content = guide.intro[i];
  document.querySelectorAll('[data-locale]').forEach(node => { node.hidden = node.dataset.locale !== language; });
  document.querySelectorAll('[data-guide-label]').forEach(node => node.setAttribute('aria-label', copy[node.dataset.guideLabel]));
  buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.language === language)));
  applyTheme();
}
buttons.forEach(button => button.addEventListener('click', () => {
  language = button.dataset.language;
  set('language', language);
  applyLanguage();
}));
toggle.addEventListener('click', () => {
  preferredTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  set('theme', preferredTheme);
  applyTheme();
});
media.addEventListener('change', applyTheme);
clear.addEventListener('click', () => { pad.value = ''; pad.focus(); });
applyLanguage();
document.querySelector('.header-tools').hidden = false;
clear.hidden = false;
