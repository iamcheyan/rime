export const labels = {
  zh: { lang: 'zh-CN', brand: '三语织', home: '返回首页', chinese: '中文 GPT‑2', japanese: '日文 Zenz', skip: '跳到正文', nav: '模型页导航', locale: '网站语言', dark: '切换深色模式', light: '切换浅色模式', eyebrow: '离线模型 / 试打指南', how: '怎么对照试打', topics: '练习目录', sources: '例句来源（固定版本）', keys: '输入键序', reading: '再打这个读音', prefix: '先打并上屏', prefixKeys: '前文按键', target: '观察候选', reference: '完整例句', off: '模型关 · 文档记录', on: '模型开 · 文档记录', pad: '试打区', padHint: '在这里用已安装的 Rime 试打。网页不会运行模型、保存或上传输入。', reset: '清空试打区', back: '返回模型总览' },
  en: { lang: 'en', brand: 'Triweave', home: 'Home', chinese: 'Chinese GPT‑2', japanese: 'Japanese Zenz', skip: 'Skip to content', nav: 'Model guides', locale: 'Site language', dark: 'Switch to dark mode', light: 'Switch to light mode', eyebrow: 'LOCAL MODELS / TYPING GUIDE', how: 'How to compare', topics: 'Practice sections', sources: 'Example sources (pinned revision)', keys: 'Type these keys', reading: 'Then type this reading', prefix: 'Type and commit first', prefixKeys: 'Context keys', target: 'Look for', reference: 'Full sentence', off: 'Model off · documented', on: 'Model on · documented', pad: 'Practice area', padHint: 'Try the examples here with Rime already installed. This site does not run the model, save, or upload your typing.', reset: 'Clear practice area', back: 'Back to model overview' },
  ja: { lang: 'ja', brand: '三語織', home: 'ホーム', chinese: '中国語 GPT‑2', japanese: '日本語 Zenz', skip: '本文へ移動', nav: 'モデルガイド', locale: 'サイトの言語', dark: 'ダークモードに切り替え', light: 'ライトモードに切り替え', eyebrow: 'オフラインモデル / 入力練習', how: '比較の手順', topics: '練習の目次', sources: '例文の出典（固定リビジョン）', keys: '入力キー', reading: '次にこの読みを入力', prefix: '先に入力して確定', prefixKeys: '前文のキー', target: '確認する候補', reference: '例文全体', off: 'モデル無効・記録値', on: 'モデル有効・記録値', pad: '試し打ち欄', padHint: 'インストール済みの Rime で試せます。サイト上でモデルは動作せず、入力も保存・送信しません。', reset: '試し打ち欄を消去', back: 'モデル一覧へ戻る' },
};

Object.assign(labels.zh, { baseline: '基线参考', prototype: '原型输出（未部署）', try: '到试打区 ↑', install: '当前模型安装与配置' });
Object.assign(labels.en, { baseline: 'Baseline reference', prototype: 'Prototype output (not deployed)', try: 'Go to practice area ↑', install: 'Current model installation and setup' });
Object.assign(labels.ja, { baseline: '基準の参照表記', prototype: '試作出力（未導入）', try: '試し打ち欄へ ↑', install: '現行のモデル導入・設定手順' });

export const guides = {
  chinese: {
    lang: 'zh-CN', scheme: 'sbzr', shortcut: ['Ctrl', 'Shift', 'F8'], install: 'documents/sbzr_model_guide.md',
    title: ['中文模型 · Nova GPT‑2', 'Chinese model · Nova GPT‑2', '中国語モデル · Nova GPT‑2'],
    intro: ['中文模型在本机为已有码表候选重新排序，也可以比较不同的长句切分。这里的记录用来帮助你做开关对照，不保证你的首选候选完全相同。', 'This local model reranks dictionary candidates and can compare different long-sentence segmentations. Documented results are reference points, not guaranteed rankings on your machine.', '端末上で辞書の候補を並べ替え、長文では区切り方も比較します。記録された結果は比較の目安で、手元での候補順を保証するものではありません。'],
    steps: [
      ['切到「双拼」（sbzr）。请先按仓库文档安装模型；网页不会判断它是否已加载。', 'Switch to Double pinyin (sbzr). Install the model using the repository guide; this page cannot tell if it has loaded.', '「双拼」（sbzr）に切り替えます。モデルの導入はリポジトリの手順を参照してください。このページでは読み込み状態を確認できません。'],
      ['先关模型，输入表中编码，记下首选、目标是否出现以及它排第几。清空未上屏的输入，开启模型，用同一串键重打一遍。', 'With the model off, type a code from the table and note the first result and the target’s rank. Clear the composition, turn the model on, and type the same code again.', 'モデルを無効にしてキーを入力し、先頭候補と目標の順位を確認します。未確定の入力を消し、モデルを有効にして同じキーを入力します。'],
      ['要检查一次空格能否上屏，再单独重打一遍，不先翻候选，直接按空格。长句表列的是练习目标，不是保证能一次上屏。', 'To test a one-Space commit, retype the code in a separate pass and press Space without inspecting the menu first. Long-sentence rows are practice targets, not guaranteed commits.', '一度のスペースで確定できるか試す場合は、別に打ち直し、候補を見ずにスペースを押します。長文欄は練習目標であり、一発確定を保証しません。'],
    ],
  },
  japanese: {
    lang: 'ja', scheme: 'jaroomaji', shortcut: ['Ctrl', 'Shift', 'J'], install: 'experiments/japanese-gpt2/README.md',
    title: ['日文模型 · Zenzai', 'Japanese model · Zenzai', '日本語モデル · Zenzai'],
    intro: ['同一个读音，换一段前文，就可能该选另一个汉字词。Zenzai 用已经上屏的日文给当前候选排序，不会凭空造出词库里没有的词。', 'The same reading may call for different kanji depending on the context. Zenzai uses previously committed Japanese to rerank existing candidates; it does not invent dictionary entries.', '同じ読みでも、前後の意味によって選ぶ漢字が変わります。Zenzai は確定済みの日本語を見て既存の候補を並べ替え、辞書にない語を生成しません。'],
    steps: [
      ['确认已安装 Zenzai，再用 F4 选「日语」（jaroomaji）。在日语方案内用上方快捷键切换 Zenzオフ / Zenzオン。', 'Make sure Zenzai is installed, then use F4 to select Japanese (jaroomaji). While in that schema, use the shortcut above to switch between Zenzオフ (off) and Zenzオン (on).', 'Zenzai の導入を確認し、F4 で「日本語」（jaroomaji）を選びます。その方式内で上のショートカットを使い、Zenzオフ / Zenzオンを切り替えます。'],
      ['A（模型关）：先设为 Zenzオフ。在同一个输入框用输入法逐段打出并确认前文，不要粘贴；键序里的空格只表示分段。再打目标读音，停在候选窗，不要上屏目标词，也不要输入例句后半。', 'A (model off): Set Zenzオフ before typing. In one field, type and commit each prefix segment through Rime; do not paste the prefix. Spaces in the keys mark segment boundaries. Type only the target reading and stop at the menu without committing a candidate or typing the rest of the sentence.', 'A（モデル無効）：最初に Zenzオフにします。同じ入力欄で前文を区切りごとに Rime で入力・確定し、貼り付けはしません。キー列の空白は区切りです。対象語の読みだけを入力し、候補が出たら確定せずに止めます。例文の続きは入力しません。'],
      ['B（模型开）：取消未上屏的目标读音，最好另用一个空白输入框，不要只靠回车假定上下文已清空。先切到 Zenzオン，再逐段重打并确认完全相同的前文，最后重打相同的目标读音。只开模型重打读音，前文不会补进模型。', 'B (model on): Cancel the uncommitted reading and preferably start in a fresh field; do not assume Enter alone reset the context. Set Zenzオン first, then retype and commit the exact same prefix before retyping the same reading. Toggling on and retyping only the reading does not give the model that prefix.', 'B（モデル有効）：未確定の読みを取り消し、できれば新しい入力欄で始めます。Enter だけで文脈が消えたとは考えないでください。先に Zenzオンにし、まったく同じ前文を打ち直して確定してから、同じ読みを入力します。有効にして読みだけを打ち直しても、その前文はモデルに渡りません。'],
      ['两轮都记录首选、目标的名次（翻页仍未找到也记下）和是否出现「〔Zenz〕」。取消而不选目标词，可减少个人词频的干扰。想比较不同前文时，保持读音不变，另做一组开关对照。', 'For each pass, record the first candidate, the target’s rank (or whether it is still missing after paging), and whether 〔Zenz〕 appears. Cancel rather than selecting the target to avoid training the user dictionary. To compare different contexts, keep the reading fixed and run a separate off/on pair.', '各回で先頭候補、対象語の順位（ページをめくっても出なければその旨）、〔Zenz〕表示の有無を記録します。学習の影響を抑えるため、対象語を選ばずに取り消します。前文の違いを比べる場合は読みを変えず、別のオン・オフ比較を行います。'],
    ],
  },
};