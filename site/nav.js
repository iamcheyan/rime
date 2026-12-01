(() => {
'use strict';
const picker = document.getElementById('language');
const header = document.querySelector('.site-header');
const toggle = header?.querySelector('.nav-toggle');
const trigger = picker?.querySelector('.lang-trigger');
const code = picker?.querySelector('.lang-code');
const buttons = picker ? [...picker.querySelectorAll('[data-language]')] : [];
const labels = ['zh', 'en', 'ja'];
const codes = { zh: 'ZH', en: 'EN', ja: 'JA' };

function storedLanguage() {
  try {
    const value = localStorage.getItem('rime-language');
    return labels.includes(value) ? value : null;
  } catch { return null; }
}

function browserLanguage() {
  return navigator.languages
    .map(tag => tag.split('-')[0])
    .find(tag => labels.includes(tag)) || 'zh';
}

function syncHeaderLanguage(lang) {
  header?.querySelectorAll('[data-locale]').forEach(node => {
    node.hidden = node.dataset.locale !== lang;
  });
  if (code) code.textContent = codes[lang] || lang.toUpperCase();
}

function applyHeaderLanguage(lang) {
  syncHeaderLanguage(lang);
  buttons.forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.language === lang));
  });
}

function closeMenu() {
  if (picker?.querySelector('.lang-menu')?.contains(document.activeElement)) trigger.focus();
  picker?.classList.remove('is-open');
  trigger?.setAttribute('aria-expanded', 'false');
}

function closeNav() {
  if (toggle?.getClientRects().length && header.querySelector('.site-nav')?.contains(document.activeElement)) toggle.focus();
  header?.classList.remove('nav-open');
  toggle?.setAttribute('aria-expanded', 'false');
}

trigger?.addEventListener('click', () => {
  const open = !picker.classList.contains('is-open');
  picker.classList.toggle('is-open', open);
  trigger.setAttribute('aria-expanded', String(open));
});

buttons.forEach(button => {
  button.addEventListener('click', () => {
    const lang = button.dataset.language;
    applyHeaderLanguage(lang);
    closeMenu();
    // Page-level copy handlers also react to this click; refresh once they run.
    setTimeout(() => applyHeaderLanguage(storedLanguage() || lang), 0);
  });
});

toggle?.addEventListener('click', () => {
  const open = !header.classList.contains('nav-open');
  header.classList.toggle('nav-open', open);
  toggle.setAttribute('aria-expanded', String(open));
});

header?.querySelectorAll('.site-nav a').forEach(link => {
  link.addEventListener('click', closeNav);
});

document.addEventListener('click', event => {
  if (picker && !picker.contains(event.target)) closeMenu();
});

document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    closeMenu();
    closeNav();
  }
});

const pressed = buttons.find(button => button.getAttribute('aria-pressed') === 'true');
// app.js resolves the page language first and sets <html lang>; follow it so the
// compact label never disagrees with the rendered copy.
function initialLanguage() {
  const htmlLang = document.documentElement.lang;
  if (labels.includes(htmlLang)) return htmlLang;
  return pressed?.dataset.language || storedLanguage() || browserLanguage();
}
applyHeaderLanguage(initialLanguage());
requestAnimationFrame(() => applyHeaderLanguage(initialLanguage()));

// Page-level language handlers update aria-pressed; keep the compact label in sync.
const observer = new MutationObserver(() => {
  const active = buttons.find(button => button.getAttribute('aria-pressed') === 'true');
  const htmlLang = document.documentElement.lang;
  const target = labels.includes(htmlLang) ? htmlLang : active?.dataset.language;
  if (target) syncHeaderLanguage(target);
});
buttons.forEach(button => observer.observe(button, { attributes: true, attributeFilter: ['aria-pressed'] }));
observer.observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
header?.classList.add('nav-ready');
header?.querySelector('.header-tools')?.removeAttribute('hidden');
})();
