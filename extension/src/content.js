(() => {
  'use strict';

  const api = globalThis.browser ?? globalThis.chrome;
  const SCHEMES = ['sbzr', 'sbzr_pinyin'];
  const LABELS = { sbzr: '双拼', sbzr_pinyin: '全拼' };
  const PAGE_SIZE = 6;
  let scheme = 'sbzr';
  let dicts;
  let loading;
  let target;
  let code = '';
  let candidates = [];
  let selected = 0;

  const host = document.createElement('div');
  host.style.cssText = 'all:initial;position:fixed;z-index:2147483647;';
  const shadow = host.attachShadow({ mode: 'open' });
  const style = document.createElement('style');
  style.textContent = `
    .popup{display:none;position:fixed;max-width:min(720px,90vw);padding:7px 9px;background:#252525;color:#eee;border:1px solid #555;border-radius:8px;box-shadow:0 4px 18px #0008;font:14px/1.5 system-ui,sans-serif;white-space:nowrap}
    .head{color:#9ccfff;font-size:12px;margin:0 8px 3px 2px}.item{display:inline-block;padding:2px 7px;border-radius:4px}.active{background:#46566a}.label{color:#999;font-size:11px;margin-right:4px}
    .toast{display:none;position:fixed;top:18px;left:50%;transform:translateX(-50%);padding:6px 12px;background:#222;color:#fff;border:1px solid #555;border-radius:6px;font:13px system-ui,sans-serif}
  `;
  const popup = document.createElement('div');
  popup.className = 'popup';
  const toast = document.createElement('div');
  toast.className = 'toast';
  shadow.append(style, popup, toast);
  (document.documentElement || document).append(host);

  function loadDict() {
    if (dicts) return Promise.resolve(dicts);
    if (!loading) loading = fetch(api.runtime.getURL('dict.json')).then((response) => {
      if (!response.ok) throw new Error(`Dictionary load failed: ${response.status}`);
      return response.json();
    }).then((data) => {
      if (!data.sbzr || !data.sbzr_pinyin) throw new Error('Dictionary is missing an input scheme');
      dicts = data;
      return dicts;
    }).catch((error) => { loading = null; console.error('[WebIME]', error); throw error; });
    return loading;
  }

  function editable(el) {
    if (!(el instanceof HTMLElement)) return false;
    if (el.isContentEditable) return true;
    if (el.readOnly || el.disabled || /(?:one-time-code|cc-)/i.test(el.autocomplete || '')) return false;
    return el instanceof HTMLTextAreaElement || (el instanceof HTMLInputElement && /^(text|search)$/i.test(el.type));
  }

  function setRangeText(el, text) {
    if (el.isContentEditable || el.getAttribute('role') === 'textbox') {
      const selection = getSelection();
      if (!selection?.rangeCount) { el.append(document.createTextNode(text)); return; }
      const range = selection.getRangeAt(0);
      if (!el.contains(range.startContainer) || !el.contains(range.endContainer)) {
        range.selectNodeContents(el); range.collapse(false);
      }
      range.deleteContents();
      const node = document.createTextNode(text);
      range.insertNode(node);
      range.setStartAfter(node); range.collapse(true);
      selection.removeAllRanges(); selection.addRange(range);
      el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }));
      return;
    }
    const start = el.selectionStart ?? el.value.length;
    const end = el.selectionEnd ?? start;
    el.setRangeText(text, start, end, 'end');
    el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }));
  }

  function hide() { popup.style.display = 'none'; }
  function position() {
    if (!target) return;
    let rect;
    if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
      rect = target.getBoundingClientRect();
      popup.style.left = `${Math.max(4, rect.left)}px`;
      popup.style.top = `${Math.min(innerHeight - 40, rect.bottom + 4)}px`;
    } else {
      const selection = getSelection();
      rect = selection?.rangeCount ? selection.getRangeAt(0).getBoundingClientRect() : target.getBoundingClientRect();
      popup.style.left = `${Math.max(4, rect.left)}px`;
      popup.style.top = `${Math.min(innerHeight - 40, Math.max(4, rect.bottom + 4))}px`;
    }
  }
  function render() {
    if (!code) { hide(); return; }
    popup.replaceChildren();
    const head = document.createElement('span');
    head.className = 'head'; head.textContent = `${LABELS[scheme]} · ${code}`; popup.append(head);
    candidates.slice(0, PAGE_SIZE).forEach((word, index) => {
      const item = document.createElement('span'); item.className = `item${index === selected ? ' active' : ''}`;
      const label = document.createElement('span'); label.className = 'label'; label.textContent = index === 0 ? '␣' : `${index}`;
      item.append(label, document.createTextNode(word)); popup.append(item);
    });
    popup.style.display = 'block'; position();
  }
  function update() {
    const words = dicts?.[scheme]?.[code];
    candidates = Array.isArray(words) ? words : [];
    selected = 0;
    render();
  }
  function commit(text) {
    if (text && target) setRangeText(target, text);
    code = ''; candidates = []; selected = 0; hide();
  }
  function switchScheme() {
    scheme = SCHEMES[1 - SCHEMES.indexOf(scheme)];
    code = ''; candidates = []; hide();
    toast.textContent = `声笔自然 · ${LABELS[scheme]}`;
    toast.style.display = 'block';
    clearTimeout(switchScheme.timer);
    switchScheme.timer = setTimeout(() => { toast.style.display = 'none'; }, 1100);
  }

  document.addEventListener('keydown', async (event) => {
    if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === 'p' && !event.altKey && !event.metaKey) {
      event.preventDefault(); event.stopPropagation(); switchScheme(); return;
    }
    const active = event.composedPath().find(editable) || document.activeElement;
    if (!editable(active) || event.isComposing || event.defaultPrevented) return;
    if (active !== target) { code = ''; candidates = []; hide(); target = active; }
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    if (/^[a-z]$/i.test(event.key)) {
      event.preventDefault(); event.stopPropagation();
      code += event.key.toLowerCase();
      if (!dicts) {
        try { await loadDict(); } catch { return; }
      }
      update(); return;
    }
    if (event.key === ' ' && code) {
      event.preventDefault(); event.stopPropagation(); commit(candidates[selected] || code); return;
    }
    if (event.key === 'Backspace' && code) {
      event.preventDefault(); event.stopPropagation(); code = code.slice(0, -1); update(); return;
    }
    if (event.key === 'Escape' && code) {
      event.preventDefault(); event.stopPropagation(); code = ''; candidates = []; hide(); return;
    }
    if (/^[1-5]$/.test(event.key) && code && candidates.length) {
      const index = Number(event.key);
      if (candidates[index]) { event.preventDefault(); event.stopPropagation(); commit(candidates[index]); }
      return;
    }
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && candidates.length) {
      event.preventDefault(); event.stopPropagation(); selected = (selected + (event.key === 'ArrowDown' ? 1 : -1) + candidates.length) % candidates.length; render(); return;
    }
    if (event.key === 'Enter' && code) {
      event.preventDefault(); event.stopPropagation(); commit(candidates[selected] || code);
    }
  }, true);

  document.addEventListener('focusin', (event) => {
    const active = event.composedPath().find(editable);
    if (active !== target) { target = active; code = ''; candidates = []; hide(); }
  }, true);
  document.addEventListener('click', (event) => { if (!host.contains(event.target) && !target?.contains(event.target)) { if (!code) hide(); } }, true);
  window.addEventListener('resize', position);
  window.addEventListener('scroll', position, true);
})();
