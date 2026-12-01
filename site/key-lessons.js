import lessons from './key-lessons-data.js?v=10';

const copy = {
  zh: { title: key => `${key} 键 · 韵母练习`, close: '关闭练习', final: '韵母', letter: '单字双拼', word: '词组编码', sentence: '例句', breakdown: '先打声母键，再打加粗的韵母键。词组按所列编码输入；例句用来理解词义，可分段试打。' },
  en: { title: key => `${key} key · Practice its finals`, close: 'Close practice', final: 'Final', letter: 'Character code', word: 'Word code', sentence: 'Example sentence', breakdown: 'Type the initial key, then the highlighted final key. Use the displayed code for the word. The sentence shows how the word is used; try it in segments.' },
  ja: { title: key => `${key} キー · 韻母の練習`, close: '練習を閉じる', final: '韻母', letter: '単字の双拼', word: '単語のコード', sentence: '例文', breakdown: '声母キーの次に、太字の韻母キーを押します。単語は表示のコードで入力します。例文は語の使い方を示すもので、区切って試し打ちできます。' },
};

const grid = document.querySelector('#key-map .keyboard-grid');
const overlay = document.getElementById('key-lesson-overlay');
const panel = document.getElementById('key-lesson');
const title = document.getElementById('key-lesson-title');
const content = panel.querySelector('.key-lesson-body');
const close = panel.querySelector('.key-lesson-close');
const background = [...document.body.children].filter(node => node !== overlay);
let opener;
let savedInert;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function field(list, label, ...nodes) {
  const term = element('dt', '', label);
  const value = element('dd');
  value.append(...nodes);
  list.append(term, value);
}

function keySequence(code, highlighted = -1) {
  const result = element('span', 'lesson-sequence');
  [...code].forEach((key, i) => result.append(element('kbd', i === highlighted ? 'lesson-final-key' : '', key)));
  return result;
}

function exampleText(value, className = '') {
  const node = element('span', className, value);
  node.lang = 'zh-CN';
  return node;
}

function renderLesson(row, t, language) {
  const section = element('section', 'key-lesson-example');
  const heading = element('h3');
  heading.append(element('span', 'lesson-caption', t.final), element('span', 'lesson-final', row.final));
  section.append(heading);
  if (!row.text) {
    const note = Array.isArray(row.note) ? row.note[['zh', 'en', 'ja'].indexOf(language)] : row.note;
    section.append(element('p', 'lesson-code-note', note));
    return section;
  }
  const list = element('dl');
  field(list, t.letter, exampleText(row.text, 'lesson-character'), element('span', 'lesson-pinyin', row.pinyin), keySequence(row.code, 1));
  field(list, t.word, exampleText(row.word, 'lesson-word'), keySequence(row.wordCode));
  const sentence = exampleText('');
  const i = row.sentence.indexOf(row.word);
  sentence.append(row.sentence.slice(0, i), element('strong', '', row.word), row.sentence.slice(i + row.word.length));
  field(list, t.sentence, sentence);
  section.append(list);
  return section;
}

function openLesson(button) {
  const key = button.dataset.key;
  const language = document.documentElement.lang.split('-')[0];
  const t = copy[language] || copy.zh;
  opener = button;
  title.textContent = t.title(key.toUpperCase());
  close.setAttribute('aria-label', t.close);
  content.replaceChildren(element('p', 'lesson-code-note', t.breakdown), ...lessons[key].map(row => renderLesson(row, t, language)));
  savedInert = background.map(node => node.inert);
  background.forEach(node => { node.inert = true; });
  document.body.classList.add('key-lesson-open');
  overlay.hidden = false;
  content.scrollTop = 0;
  close.focus();
}

function closeLesson() {
  if (overlay.hidden) return;
  overlay.hidden = true;
  document.body.classList.remove('key-lesson-open');
  background.forEach((node, i) => { node.inert = savedInert[i]; });
  opener.focus({ preventScroll: true });
}

for (const cell of grid.querySelectorAll('.key-row li')) {
  const key = cell.querySelector('kbd').textContent.toLowerCase();
  if (!lessons[key]?.length) continue;
  const button = element('button', 'control keycap');
  button.type = 'button';
  button.dataset.key = key;
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-controls', panel.id);
  button.append(...cell.childNodes);
  cell.append(button);
  button.addEventListener('click', () => openLesson(button));
}
close.addEventListener('click', closeLesson);
overlay.addEventListener('click', event => { if (event.target === overlay) closeLesson(); });
overlay.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    event.preventDefault();
    closeLesson();
  } else if (event.key === 'Tab') {
    const stops = [close, content, panel.querySelector('.custom-scrollbar--modal')]
      .filter(node => node && !node.classList.contains('is-inactive') && node.getAttribute('aria-hidden') !== 'true');
    const index = stops.indexOf(document.activeElement);
    if (event.shiftKey && index === 0) {
      event.preventDefault();
      stops[stops.length - 1].focus();
    } else if (!event.shiftKey && index === stops.length - 1) {
      event.preventDefault();
      stops[0].focus();
    }
  }
});
