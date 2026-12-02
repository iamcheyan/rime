'use strict';

const examples = {
  zh: { groups: ['qy', 'ba', 'ckgk', 'fagz', 'tmzs'], text: [['zh-CN', '请把草稿发给田中。']], scheme: 'SBZR' },
  ja: { groups: ['tanaka', 'sann', 'ni', 'shitagaki', 'wo', 'okutte', 'kudasai'], text: [['ja', '田中さんに下書きを送ってください。']], scheme: 'JAROOMAJI' },
  en: { groups: ['please', 'send', 'the', 'draft', 'to', 'tanaka'], text: [['en', 'Please send the draft to Tanaka.']], scheme: 'EASY_EN' },
  mix: { groups: ['qy', 'ba', 'draft', 'fagz', 'tanaka', 'sann'], text: [['zh-CN', '请把 '], ['en', 'draft'], ['zh-CN', ' 发给'], ['ja', '田中さん'], ['zh-CN', '。']], scheme: 'ZH · JA · EN' },
};

const copy = {
  zh: {
    navEncoding:'编码规则',navLanguages:'中日英',navModels:'离线模型',skip:'跳到正文',heroEyebrow:'基于 RIME / 中州韵',heroTitle:'三语织<span>中日英输入方案</span>',heroText:'中文有双拼与普通全拼，共用一套词条，按 Ctrl+Shift+P 互切。除了独立的日语和英文方案，混输方案也能在同一个候选窗提供中文双拼、日语罗马字和英文候选。中文和日语各有可选的离线模型。',heroInstall:'安装与使用',heroLearn:'看双拼怎么打',demoTitle:'输入示例',demoZh:'中文',demoJa:'日本語',demoEn:'English',demoMix:'三语对照',demoKeys:'按键',demoResult:'输入结果',demoFoot:'示例展示，不是网页输入法',tickerOne:'双拼 + 笔画',tickerTwo:'中文 / 日本語 / English',tickerThree:'本机候选排序',encodingTitle:'中文：声笔自然怎么打？',keyMapTitle:'双拼韵母键位表',keyMapHint:'按 QWERTY 键盘排列。点任一键帽，查看对应的韵母、按键示范和例句。',encodingIntro:'声笔自然是在自然码双拼上发展出来的顶功方案。双拼把一个拼音音节拆成<strong>一键声母、一键韵母</strong>；需要细分同音字时，再按笔画。下面是本项目采用的编码规则。',lessonLabel:'拆一个字',languagesTitle:'五个方案：双拼、全拼、混输、日语、英文。',languagesIntro:'中文有两种输入方式：双拼打声韵加笔画，全拼打完整拼音，两者共用同一套词条，按 Ctrl+Shift+P 切换。用 F4 选「混输」后，可逐段选词，不必按语言切换方案。同一串键可能出现多种语言的候选。',modelsTitle:'模型帮你排候选，<br>输入不必发到云端。',modelsIntro:'初次需下载权重并安装本机组件，之后推理可以离线运行。模型只给已有候选打分，不替你生成内容；关闭模型或本机组件缺失时，仍能用词库输入。',modelSpecsLink:'查看模型型号、参数与权重来源 →',modelTestLink:'Windows 模型交互测试 →',workflowTitle:'词库也能自己维护。',installTitle:'在自己的电脑上试试。',installIntro:'先安装支持 Rime 的前端，再按仓库文档放入配置并重新部署。使用离线模型时，另看对应平台的依赖和安装说明。',installOptionsTitle:'按需选择安装内容',installOptionsIntro:'安装器只添加所选方案，并把入口追加到现有 Rime 菜单；已有方案、设置和个人词库会保留。',installAllLabel:'全部',installAllTitle:'双拼 + 全拼 + 混输 + 日语 + 英文',installChineseLabel:'中文',installChineseText:'双拼与普通全拼，共用词条，可用 Ctrl+Shift+P 切换；可选 Nova GPT‑2 本地重排。',installMixLabel:'混输',installMixText:'同一个方案内逐段选择中文双拼、日语罗马字或英文候选，不使用离线模型。',installEnglishLabel:'英文',installEnglishText:'独立英文词组方案，不安装语言模型。',installJapaneseLabel:'日语',installJapaneseText:'罗马字日语方案和所需词库，可选 Zenzai 本地重排。',installModelNote:'模型不是打字必需项。Windows x64 小狼毫可试用两个用户级安装脚本；需要兼容 Lua 5.4 的 rime.dll，实机验收状态见说明。',installWindowsLink:'Windows 小狼毫：安装步骤与模型依赖 ↗',installScriptLink:'查看安装脚本与完整说明 ↗',theme:'切换深色模式',themeLight:'切换浅色模式',lang:'zh-CN'},
  en: {
    navEncoding:'Encoding',navLanguages:'Languages',navModels:'Local models',skip:'Skip to content',heroEyebrow:'RIME / Open source input',heroTitle:'Triweave<span>Chinese, Japanese &amp; English input</span>',heroText:'Chinese double pinyin and full pinyin share a dictionary; switch between them with Ctrl+Shift+P. Alongside the standalone Japanese and English schemas, the mixed schema offers Chinese double-pinyin, Japanese romaji, and English candidates in one menu. Chinese and Japanese each have an optional local model.',heroInstall:'Get started',heroLearn:'Learn the encoding',demoTitle:'Input example',demoZh:'中文',demoJa:'日本語',demoEn:'English',demoMix:'Three languages',demoKeys:'Keys',demoResult:'Result',demoFoot:'A guided example, not a web IME',tickerOne:'Double-pinyin + strokes',tickerTwo:'中文 / 日本語 / English',tickerThree:'Local ranking',encodingTitle:'Chinese: how Shengbi Ziran works',keyMapTitle:'Double-pinyin keyboard map',keyMapHint:'Select a QWERTY keycap to see its finals, typing examples, and sample sentences.',encodingIntro:'Shengbi Ziran grows from the Natural Code double-pinyin layout with a top-key approach. Each syllable becomes <strong>one initial key and one final key</strong>; strokes can refine homophones. These are the rules used by this project.',lessonLabel:'Break down one character',languagesTitle:'Five schemas: double pinyin, full pinyin, mixed, Japanese, English.',languagesIntro:'Chinese has two entry modes: double pinyin types initials, finals, and strokes; full pinyin types whole syllables. Both share one dictionary and switch with Ctrl+Shift+P. Select Mixed with F4 to choose candidates segment by segment without switching schemas. The same keys can bring up candidates in more than one language.',modelsTitle:'Rank candidates locally.<br>Your input stays on your machine.',modelsIntro:'Download the weights and native component once; inference then runs offline. The models score existing candidates rather than generating text. Turn them off and the dictionary input still works.',modelSpecsLink:'Model specifications, weights & sources →',modelTestLink:'Windows interactive model test →',workflowTitle:'Maintain the dictionary yourself.',installTitle:'Try it on your own computer.',installIntro:'Install a Rime frontend, then follow the repository setup guide and redeploy. Check the platform notes separately if you want the local models.',installOptionsTitle:'Install only what you need',installOptionsIntro:'The installer adds the selected schemas to your existing Rime menu and preserves your other schemas, settings, and personal dictionaries.',installAllLabel:'All',installAllTitle:'Double + full pinyin + mixed + Japanese + English',installChineseLabel:'Chinese',installChineseText:'Double pinyin and full pinyin sharing dictionary entries, switchable with Ctrl+Shift+P; optional local Nova GPT‑2 reranking.',installMixLabel:'Mixed',installMixText:'Choose Chinese double-pinyin, Japanese romaji, or English candidates segment by segment in one schema. No local model is used.',installEnglishLabel:'English',installEnglishText:'A standalone English words and phrases schema; no language model.',installJapaneseLabel:'Japanese',installJapaneseText:'Japanese romaji schema and dictionaries, with optional local Zenzai reranking.',installModelNote:'Models are optional. Two user-level installers are available for x64 Weasel; the host rime.dll must export the required Lua 5.4 API. See the compatibility notes.',installWindowsLink:'Windows Weasel setup and model requirements ↗',installScriptLink:'View the installer and full instructions ↗',theme:'Switch to dark mode',themeLight:'Switch to light mode',lang:'en'},
  ja: {
    navEncoding:'入力規則',navLanguages:'三言語',navModels:'オフラインモデル',skip:'本文へ移動',heroEyebrow:'RIME / オープンソース入力',heroTitle:'三語織<span>中国語・日本語・英語の入力</span>',heroText:'中国語の双拼と全拼は辞書を共有し、Ctrl+Shift+P で切り替えられます。日本語と英語の専用方式のほか、中国語の双拼・日本語のローマ字・英語の候補を一つの候補欄に出す混輸方式があります。中国語と日本語には、必要に応じて使えるローカルモデルがあります。',heroInstall:'使い始める',heroLearn:'入力規則を見る',demoTitle:'入力例',demoZh:'中文',demoJa:'日本語',demoEn:'English',demoMix:'三言語の例',demoKeys:'キー',demoResult:'結果',demoFoot:'入力法そのものではなく、操作例です',tickerOne:'双拼 + 筆画',tickerTwo:'中文 / 日本語 / English',tickerThree:'ローカル候補順位',encodingTitle:'中国語：声筆自然の入力方法',keyMapTitle:'双拼の韻母キー配列',keyMapHint:'QWERTY 配列のキーを選ぶと、対応する韻母、入力コード、例文を確認できます。',encodingIntro:'声筆自然は自然碼の双拼レイアウトをもとにした入力方式です。音節を<strong>声母キーと韻母キー</strong>に分け、同音字を絞るときは筆画を追加します。このプロジェクトで使われる規則を紹介します。',lessonLabel:'一文字を分解',languagesTitle:'五つの方式：双拼、全拼、混輸、日本語、英語。',languagesIntro:'中国語は二通り。双拼は声母・韻母と筆画、全拼は音節全体を入力し、辞書は共通で Ctrl+Shift+P により切り替えます。F4 で混輸を選べば、言語ごとに方式を切り替えず、区切りごとに候補を選べます。同じキー列で複数の言語の候補が出ることもあります。',modelsTitle:'候補をローカルで並べ替え。<br>入力をクラウドへ送らない。',modelsIntro:'重みとネイティブコンポーネントを一度導入すれば、推論はオフラインで動作します。モデルは既存候補を採点するだけで、文章を生成しません。無効にしても辞書入力は使えます。',modelSpecsLink:'モデル仕様・重み・出典 →',modelTestLink:'Windows モデル対話テスト →',workflowTitle:'辞書を自分で管理する。',installTitle:'自分の環境で試す。',installIntro:'Rime フロントエンドをインストールし、リポジトリの手順に従って再デプロイしてください。モデルを使う場合は各 OS の依存関係も確認します。',installOptionsTitle:'必要な方式だけを選んで導入',installOptionsIntro:'選んだ方式だけを既存の Rime メニューに追加します。他の方式、設定、個人辞書はそのまま残ります。',installAllLabel:'すべて',installAllTitle:'双拼 + 全拼 + 混輸 + 日本語 + 英語',installChineseLabel:'中国語',installChineseText:'双拼と全拼。辞書を共有し、Ctrl+Shift+P で切り替えます。Nova GPT‑2 による再順位付けは任意です。',installMixLabel:'混輸',installMixText:'一つの方式で中国語の双拼・日本語のローマ字・英語の候補を区切りごとに選べます。ローカルモデルは使いません。',installEnglishLabel:'英語',installEnglishText:'英単語・フレーズの独立スキーマ。言語モデルは導入しません。',installJapaneseLabel:'日本語',installJapaneseText:'ローマ字日本語入力と辞書。Zenzai による候補の再順位付けは任意です。',installModelNote:'モデルなしでも入力できます。x64 小狼毫向けのユーザー単位インストーラーを二つ用意しました。Lua 5.4 API 対応の rime.dll が必要です。互換性の注意を確認してください。',installWindowsLink:'Windows 小狼毫の導入手順とモデルの動作要件 ↗',installScriptLink:'インストーラーと詳しい手順を見る ↗',theme:'ダークモードに切り替え',themeLight:'ライトモードに切り替え',lang:'ja'}
};

const selectorCopy = {
  en: {
    '.lesson-keys span:nth-child(1)':'<kbd>S</kbd> initial sh','.lesson-keys span:nth-child(2)':'<kbd>V</kbd> final ui','.lesson-keys span:nth-child(3)':'<kbd>I</kbd> first stroke: vertical','.lesson-keys span:nth-child(4)':'<kbd>A</kbd> second stroke: hook','.rules article:nth-child(1) .index':'01 · Single character','.rules article:nth-child(2) .index':'02 · Two-character word','.rules article:nth-child(3) .index':'03 · Three-character word','.rules article:nth-child(4) .index':'04 · Four or more characters','.rules article:nth-child(1) h3':'Start with sound, then add strokes','.rules article:nth-child(1) p':'Two keys can find a character. Four keys add its first and second strokes: 水 <code>sv → svia</code>; 就 <code>jqoe</code>. Shortcuts and longer codes depend on the dictionary.','.rules article:nth-child(2) h3':'Two double-pinyin pairs','.rules article:nth-child(2) p':'Initial + final for the first character, followed by initial + final for the second: 关系 <code>gr + xi → grxi</code>.','.rules article:nth-child(3) h3':'Initials, then the last pair','.rules article:nth-child(3) p':'示范区 takes 示 <code>s</code>, 范 <code>f</code>, and 区 <code>qu</code>: <code>sfqu</code>.','.rules article:nth-child(4) h3':'First three initials + last initial','.rules article:nth-child(4) p':'下班路上 becomes <code>xb ls → xbls</code>. The dictionary also has 5-character 国土交通省 <code>gtjs</code> and 年金事务所 <code>njss</code>; 6-character 国民健康保险 <code>gmjx</code> and 东京工业大学 <code>djgx</code>; and the 8-character 出入国在留管理局 <code>crgj</code>. Shortcuts and common abbreviations may use their own codes.','.code-notes>div:nth-child(1) h3':'Initials to remember','.code-notes>div:nth-child(1) p':'<code>z</code> covers z / zh, <code>c</code> covers c / ch, and <code>s</code> covers s / sh. V is the zero initial for vowel-first syllables, such as 爱 <code>vl</code>.','.code-notes>div:nth-child(2) h3':'Five keys for five strokes','.model-cards article:nth-child(1) h3':'Nova v1 GPT-2','.model-cards article:nth-child(2) h3':'Zenz v3.2','.extras .section-head .index':'04 / WORKFLOW','.install .index':'05 / GET STARTED','.lang-cards article:nth-child(1) h3':'Double pinyin','.lang-cards article:nth-child(1) p':'Natural Code double pinyin plus strokes; add first and second strokes to separate homophones.','.lang-cards article:nth-child(1) div':'<code>wfjm</code> → 文件','.lang-cards article:nth-child(2) h3':'Full pinyin','.lang-cards article:nth-child(2) p':'Shares the same dictionary with double pinyin and accepts whole syllables; four-plus-character abbreviations still work.','.lang-cards article:nth-child(2) div':'<code>wenjian</code> → 文件 · <code>xbls</code> → 下班路上','.lang-cards article:nth-child(3) h3':'Mixed','.lang-cards article:nth-child(3) p':'Chinese double-pinyin, Japanese romaji, and English candidates share one menu. When codes overlap, choose the candidate you want.','.lang-cards article:nth-child(3) div':'<code>draft</code> → <span lang="en">draft</span> · <code>nihon</code> → <span lang="ja">日本</span>','.lang-cards article:nth-child(4) h3':'Japanese','.lang-cards article:nth-child(4) p':'Romaji to kana, with Kanji candidates when available.','.lang-cards article:nth-child(4) div':'<code>nihon</code> → <span lang="ja">日本</span>','.lang-cards article:nth-child(5) h3':'English','.lang-cards article:nth-child(5) p':'English words and phrases from the easy_en dictionary, or direct text input.','.lang-cards article:nth-child(5) div':'<code>cherrypick</code> → <span lang="en">cherry-pick</span>','.mixed .index':'Segmented selection · mixed schema','.section#languages .aside':'Switch the two Chinese modes with <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>P</kbd>; <kbd>Ctrl</kbd> + <kbd>,</kbd> returns to double pinyin, <kbd>Ctrl</kbd> + <kbd>.</kbd> goes to Japanese. Press <kbd>F4</kbd> for the mixed schema or anything else.','.model-cards article:nth-child(1) .index':'Chinese / Shengbi Ziran','.model-cards article:nth-child(1) p':'Nova scores Chinese candidates returned by Rime using recently committed text, so the next word can fit the sentence.','.model-cards article:nth-child(1) .model-example small':'With the same following code (siye), committed context changes the sentence: “失业” → “事业”, or “失业” → “视野”. Isolated replay evidence; ranking can vary by dictionary and history.','.model-cards article:nth-child(1) footer a':'Chinese model guide & practice →','.model-cards article:nth-child(2) .index':'Japanese / Romaji','.model-cards article:nth-child(2) p':'Zenz uses committed Japanese context to rerank candidates for the current reading. The same sound can point to different Kanji in different contexts.','.model-cards article:nth-child(2) .model-example small':'A same-reading example; it is not a guarantee of first place.','.model-cards article:nth-child(2) footer a':'Japanese model guide & practice →','.section#models .aside':'The two models belong to separate Chinese and Japanese schemas, and the mixed schema uses no model. Chinese double and full pinyin share entries but use different code entry. Turn a model off if typing feels slow.','.extras-grid article:nth-child(1) h3':'Personal dictionary and frequency','.extras-grid article:nth-child(1) p':'Add shortcuts, user words, and Lua frequency tuning. Frequently selected words can rise over time. OpenCC can also switch Simplified and Traditional output.','.extras-grid article:nth-child(2) h3':'Nova Editor','.extras-grid article:nth-child(2) p':'The companion Chrome extension helps browse, search, and maintain large dictionaries. It is not the Nova language model above.','.extras-grid article:nth-child(3) h3':'Multi-device sync','.extras-grid article:nth-child(3) p':'Use Rime sync for input habits, with optional import and export between the extension and the system dictionary. This is not cloud inference.','.platforms div:nth-child(1) b':'macOS','.platforms div:nth-child(1) span':'Squirrel / Fcitx5','.platforms div:nth-child(2) b':'Windows','.platforms div:nth-child(2) span':'Weasel','.platforms div:nth-child(3) b':'Linux','.platforms div:nth-child(3) span':'Fcitx5 + Rime','.platforms .button':'Open the GitHub setup guide ↗','.site-footer p':'This is an introduction site for <a href="https://github.com/iamcheyan/rime">iamcheyan/rime</a>, not the official website of Rime or the upstream Shengbi project.','.site-footer>a:last-child':'Back to top ↑'
  },
  ja: {
    '.lesson-keys span:nth-child(1)':'<kbd>S</kbd> 声母 sh','.lesson-keys span:nth-child(2)':'<kbd>V</kbd> 韻母 ui','.lesson-keys span:nth-child(3)':'<kbd>I</kbd> 最初の筆画：竖','.lesson-keys span:nth-child(4)':'<kbd>A</kbd> 次の筆画：折','.rules article:nth-child(1) .index':'01 · 一文字','.rules article:nth-child(2) .index':'02 · 二文字語','.rules article:nth-child(3) .index':'03 · 三文字語','.rules article:nth-child(4) .index':'04 · 四文字以上','.rules article:nth-child(1) h3':'音を入力して、筆画で絞る','.rules article:nth-child(1) p':'二つのキーで文字を検索し、必要なら最初の二画を追加します：水 <code>sv → svia</code>、就 <code>jqoe</code>。短縮コードや長いコードは辞書によって異なります。','.rules article:nth-child(2) h3':'二つの双拼を続ける','.rules article:nth-child(2) p':'一文字目の声母・韻母と、二文字目の声母・韻母を続けます：关系 <code>gr + xi → grxi</code>。','.rules article:nth-child(3) h3':'最初の声母と最後の双拼','.rules article:nth-child(3) p':'示范区は 示 <code>s</code>、范 <code>f</code>、区 <code>qu</code>：<code>sfqu</code>。','.rules article:nth-child(4) h3':'最初の三文字 + 最後の声母','.rules article:nth-child(4) p':'下班路上は <code>xb ls → xbls</code>。辞書には、5文字の国土交通省 <code>gtjs</code>、年金事务所 <code>njss</code>、6文字の国民健康保险 <code>gmjx</code>、东京工业大学 <code>djgx</code>、8文字の出入国在留管理局 <code>crgj</code> もあります。ショートカットには独自のコードがある場合もあります。','.code-notes>div:nth-child(1) h3':'声母のポイント','.code-notes>div:nth-child(1) p':'<code>z</code> は z / zh、<code>c</code> は c / ch、<code>s</code> は s / sh。母音で始まる音節はゼロ声母 v を使います。爱 は <code>vl</code> です。','.code-notes>div:nth-child(2) h3':'五つの筆画キー','.model-cards article:nth-child(1) h3':'Nova v1 GPT-2','.model-cards article:nth-child(2) h3':'Zenz v3.2','.extras .section-head .index':'04 / WORKFLOW','.install .index':'05 / GET STARTED','.lang-cards article:nth-child(1) h3':'双拼','.lang-cards article:nth-child(1) p':'自然碼の双拼と筆画。同音字を絞るときは最初と次の筆画を追加します。','.lang-cards article:nth-child(1) div':'<code>wfjm</code> → 文件','.lang-cards article:nth-child(2) h3':'全拼','.lang-cards article:nth-child(2) p':'双拼と同じ辞書を使い、音節全体を入力します。四文字以上の短縮コードも使えます。','.lang-cards article:nth-child(2) div':'<code>wenjian</code> → 文件 · <code>xbls</code> → 下班路上','.lang-cards article:nth-child(3) h3':'混輸','.lang-cards article:nth-child(3) p':'中国語の双拼・日本語のローマ字・英語の候補が一つの候補欄に出ます。入力コードが重なるときは、目的の候補を選びます。','.lang-cards article:nth-child(3) div':'<code>draft</code> → <span lang="en">draft</span> · <code>nihon</code> → <span lang="ja">日本</span>','.lang-cards article:nth-child(4) h3':'日本語','.lang-cards article:nth-child(4) p':'ローマ字から仮名へ。候補から漢字も選べます。','.lang-cards article:nth-child(4) div':'<code>nihon</code> → <span lang="ja">日本</span>','.lang-cards article:nth-child(5) h3':'英語','.lang-cards article:nth-child(5) p':'easy_en 辞書から単語やフレーズを候補にできます。直接入力も可能です。','.lang-cards article:nth-child(5) div':'<code>cherrypick</code> → <span lang="en">cherry-pick</span>','.mixed .index':'分節入力の例 · 混輸','.section#languages .aside':'中国語の二方式は <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>P</kbd>、<kbd>Ctrl</kbd> + <kbd>,</kbd> で双拼、<kbd>Ctrl</kbd> + <kbd>.</kbd> で日本語へ。<kbd>F4</kbd> で混輸などの方式メニューを開きます。','.model-cards article:nth-child(1) .index':'中国語 / 声筆自然','.model-cards article:nth-child(1) p':'ローカル GPT-2 が、確定済みの中国語の前文を使い、Rime が返した後続候補を採点します。前後の文脈に合わせて文全体の意味に沿う候補を選びやすくします。','.model-cards article:nth-child(1) .model-example small':'確定済みの前文が「登上山顶可以开阔」の場合も、後続コードは siye です。隔離テストではオフで「失业」、オンで「视野」が確定しました。','.model-cards article:nth-child(1) footer a':'中国語モデルの説明と練習 →','.model-cards article:nth-child(2) .index':'日本語 / ローマ字','.model-cards article:nth-child(2) p':'Zenz は確定済みの日本語文脈を使い、現在の読みの候補を並べ替えます。同じ音でも文脈によって漢字が変わります。','.model-cards article:nth-child(2) .model-example small':'同音語の例であり、常に先頭になるとは限りません。','.model-cards article:nth-child(2) footer a':'日本語モデルの説明と練習 →','.section#models .aside':'二つのモデルは中国語と日本語の別々の方式に属し、混輸方式はモデルを使いません。双拼と全拼は辞書を共有しますが入力コードが異なります。遅く感じるときはモデルを無効にできます。','.extras-grid article:nth-child(1) h3':'個人辞書と頻度','.extras-grid article:nth-child(1) p':'ショートカット、ユーザー辞書、Lua による頻度調整に対応します。よく選ぶ語は徐々に上位になります。OpenCC で簡体字・繁体字も切り替えられます。','.extras-grid article:nth-child(2) h3':'Nova Editor','.extras-grid article:nth-child(2) p':'Chrome 拡張で大きな辞書を閲覧、検索、管理できます。上の Nova 言語モデルとは別の機能です。','.extras-grid article:nth-child(3) h3':'複数端末の同期','.extras-grid article:nth-child(3) p':'Rime の同期で入力習慣を管理できます。拡張とシステム辞書の間で辞書を入出力することもできます。','.platforms div:nth-child(1) b':'macOS','.platforms div:nth-child(1) span':'Squirrel / Fcitx5','.platforms div:nth-child(2) b':'Windows','.platforms div:nth-child(2) span':'Weasel','.platforms div:nth-child(3) b':'Linux','.platforms div:nth-child(3) span':'Fcitx5 + Rime','.platforms .button':'GitHub の手順を見る ↗','.site-footer p':'これは <a href="https://github.com/iamcheyan/rime">iamcheyan/rime</a> の紹介サイトです。Rime や声筆プロジェクトの公式サイトではありません。','.site-footer>a:last-child':'トップへ戻る ↑'
  }
};

// Keep the source-language sample characters even when the surrounding UI changes.
for (const [lang, labels] of Object.entries({
  en: { sections: ['01 / ENCODING', '02 / LANGUAGES', '03 / LOCAL MODELS'], stroke: ['Bent', 'Horizontal', 'Left-falling', 'Vertical', 'Dot / right-falling'], off: 'Off', on: 'On', brand: 'Triweave' },
  ja: { sections: ['01 / 入力規則', '02 / 対応言語', '03 / オフラインモデル'], stroke: ['折れ', '横画', '左払い', '縦画', '点・右払い'], off: 'オフ', on: 'オン', brand: '三語織' },
})) {
  const text = selectorCopy[lang];
  text['.header .brand-name'] = labels.brand;
  text['.site-footer .brand-name'] = labels.brand;
  text['#encoding > .section-head .index'] = labels.sections[0];
  text['#languages .section-head .index'] = labels.sections[1];
  text['#models > .section-head .index'] = labels.sections[2];
  text['#encoding > .aside'] = lang === 'en'
    ? 'Upstream Shengbi Ziran uses <em>dinggong</em>: when the code boundary is clear, the next input can commit the previous item. <strong>This project does not force a commit at four keys.</strong> Keep typing or choose a candidate and press Space. <a href="https://sbxlm.github.io/sbzr/">Upstream guide ↗</a> · <a href="https://github.com/iamcheyan/rime/blob/main/scripts/gen_sbzr_dict.py">Encoding source ↗</a>'
    : '上流の声筆自然では、コードの区切りが明確なとき、次の入力で前の候補を確定する「頂功」を使います。<strong>このプロジェクトの既定では、4 キーで強制確定しません。</strong> 続けて入力するか、候補を選んでスペースで確定できます。<a href="https://sbxlm.github.io/sbzr/">上流の解説 ↗</a> · <a href="https://github.com/iamcheyan/rime/blob/main/scripts/gen_sbzr_dict.py">入力規則の実装 ↗</a>';
  for (const [bad, good] of [['.section#languages .aside', '#languages .aside'], ['.section#models .aside', '#models > .aside']]) {
    if (bad in text) { text[good] = text[bad]; delete text[bad]; }
  }
  for (const [i, key] of [...'AEUIO'].entries()) {
    text[`.strokes span:nth-child(${i + 1})`] = `<kbd>${key}</kbd> ${labels.stroke[i]}`;
  }
  text['.model-example .model-off'] = labels.off;
  text['.model-example .model-on'] = labels.on;
}
Object.assign(selectorCopy.ja, { '.extras .section-head .index': '04 / 辞書管理', '.install .index': '05 / 導入' });



const buttons = [...document.querySelectorAll('[data-demo]')];
const keys = document.getElementById('demo-keys');
const output = document.getElementById('demo-output');
const scheme = document.getElementById('demo-scheme');
const note = document.getElementById('demo-note');
const root = document.documentElement;
const language = document.getElementById('language');
const languageButtons = [...language.querySelectorAll('[data-language]')];
const themeToggle = document.getElementById('theme-toggle');
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const languages = ['zh', 'en', 'ja'];
const restore = (key, allowed) => {
  try { const value = localStorage.getItem(`rime-${key}`); return allowed.includes(value) ? value : null; }
  catch { return null; }
};
const save = (key, value) => {
  try { localStorage.setItem(`rime-${key}`, value); } catch { /* Storage may be disabled. */ }
};
const browserLang = navigator.languages.map(tag => tag.split('-')[0]).find(tag => languages.includes(tag));
let currentLang = restore('language', languages) || browserLang || 'zh';
let currentDemo = 'mix';
const exampleNotes = {
  zh: { full: '和三语示例是同一句话。按键按选词段列出，未列空格和标点。', mix: '在「混输」方案中可逐段选择中文、英文和日语候选，不必切换方案。这里仅演示按键分段，不保证首选；空格和标点未列出。' },
  en: { full: 'Same message as the three-language example. Key groups omit spaces and punctuation.', mix: 'In the Mixed schema, select Chinese, English, and Japanese candidates segment by segment without switching schemas. The key groups illustrate the segments, not guaranteed top results, and omit spaces and punctuation.' },
  ja: { full: '三言語の例と同じ文です。キーは区切って示し、スペースと句読点は省いています。', mix: '混輸では、方式を切り替えずに中国語・英語・日本語の候補を区切りごとに選べます。キー列は区切り方の例で、先頭候補は保証しません。スペースと句読点は省いています。' },
};
let chosenTheme = restore('theme', ['light', 'dark']);
const selectorNodes = new Map(Object.keys(selectorCopy.en).map(selector => {
  const node = document.querySelector(selector);
  return [selector, node && { node, original: node.innerHTML }];
}));
const interfaceCopy = {
  zh: ['站点导航','网站语言','中日英输入示例','选择示例语言','词库、编辑与同步','三语织是基于 Rime 的中日英输入方案：中文支持声笔自然双拼与全拼切换，日语用罗马字，英文直接输入单词和词组。'],
  en: ['Site navigation','Site language','Chinese, Japanese, and English typing examples','Choose an example','Dictionaries, editing, and sync','Triweave is a Rime input project for mixed Chinese, Japanese, and English, with Shengbi Ziran double pinyin, romaji, and English words and phrases.'],
  ja: ['サイト内ナビゲーション','サイトの言語','中国語・日本語・英語の入力例','入力例を選択','辞書・編集・同期','三語織は Rime ベースの混在入力プロジェクト。中国語は声筆自然の双拼、日本語はローマ字、英語は単語やフレーズを入力できます。'],
};

for (const el of document.querySelectorAll('[data-i18n^="webime"]')) {
  copy.zh[el.dataset.i18n] = el.textContent;
}

Object.assign(copy.en, {
  webimeJump: 'Download browser extension', webimeTitle: 'Triweave Web IME',
  webimeIntro: 'The 2.0.0 source supports double and full pinyin with local lookup in web fields. Press Ctrl+Shift+P to switch and Space to commit.',
  webimeEditor: 'Build 2.0.0 from source. The download buttons below are for the historical 1.1.0 prerelease.',
  webimeBuild: 'Build 2.0.0 from source →', webimeRelease: '1.1.0 prerelease and checksums', webimeChromium: 'One ZIP for both browsers. Extract it, enable developer mode on the extensions page, then load the extracted folder.',
  webimeFirefox: 'Unsigned test build. Load it temporarily from about:debugging; regular installation requires Mozilla signing.',
  webimeSafari: 'Resources for Xcode conversion on macOS, not a signed installer. This ZIP cannot be installed directly on iPhone.',
  webimeZip: 'Download for Chrome', webimeEdgeZip: 'Download for Edge',
  webimeEdge: 'Uses the shared Chrome and Edge ZIP. Extract it, enable developer mode at edge://extensions, and select Load unpacked.', webimeTestZip: 'Download test build', webimeSafariZip: 'Download conversion ZIP',
});
Object.assign(copy.ja, {
  webimeJump: 'ブラウザー拡張をダウンロード', webimeTitle: '三語織・ブラウザー入力',
  webimeIntro: '2.0.0 はウェブの入力欄で双拼・全拼の候補をローカル検索します。Ctrl+Shift+P で切り替え、Space で確定します。',
  webimeEditor: '2.0.0 はソースからビルドできます。下のボタンから入手できるのは旧版 1.1.0 のプレリリースです。',
  webimeBuild: '2.0.0 のビルド手順 →', webimeRelease: '旧版 1.1.0 とチェックサム', webimeChromium: '両ブラウザー共通です。ZIP を展開し、拡張機能の管理画面で開発者モードを有効にしてフォルダーを読み込みます。',
  webimeFirefox: '未署名のテスト版です。about:debugging から一時的に読み込めます。通常のインストールには Mozilla の署名が必要です。',
  webimeSafari: 'macOS の Xcode で変換するための素材です。署名済みアプリではなく、iPhone には直接インストールできません。',
  webimeZip: 'Chrome 版をダウンロード', webimeEdgeZip: 'Edge 版をダウンロード',
  webimeEdge: 'Chrome と共通の ZIP です。展開後、edge://extensions で開発者モードを有効にし、展開したフォルダーを読み込みます。', webimeTestZip: 'テスト版をダウンロード', webimeSafariZip: '変換用 ZIP をダウンロード',
});
for (const [lang, title, text, link] of [
  ['en', 'Triweave Web IME', 'Type Chinese in web input fields.', 'Extension and downloads'],
  ['ja', '三語織・ブラウザー入力', 'ウェブの入力欄で中国語を入力できます。', '拡張機能とダウンロード'],
]) {
  selectorCopy[lang]['.extras-grid article:nth-child(2) h3'] = title;
  selectorCopy[lang]['.extras-grid article:nth-child(2) p'] = `${text} <a href="#webime">${link} →</a>`;
}

copy.en.installMixText = 'Included with All. Choose Chinese double-pinyin, Japanese romaji, or English candidates in one schema.';
copy.ja.installMixText = '「すべて」に含まれます。一つの方式で双拼・ローマ字・英語の候補を選べます。';
Object.assign(copy.en, {
  modelHowItWorksLink: 'Architecture and files →',
  modelScienceLink: 'Model science →',
});
Object.assign(copy.ja, {
  modelHowItWorksLink: '仕組みとファイル構成 →',
  modelScienceLink: 'モデル科学 →',
});
Object.assign(selectorCopy.en, {
  '.platforms .button': 'View setup steps by platform →',
  '.extras-grid article:nth-child(3) p': 'Rime sync shares desktop input habits. The browser extension runs independently.',
});
Object.assign(selectorCopy.ja, {
  '.platforms .button': 'OS 別の導入手順を見る →',
  '.extras-grid article:nth-child(3) p': 'Rime の同期でデスクトップの入力習慣を共有できます。ブラウザー拡張は独立して動作します。',
});

function applyCopy() {
  const t = copy[currentLang];
  root.lang = t.lang;
  languageButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.language === currentLang)));
  document.querySelectorAll('[data-i18n]').forEach(el => { if (t[el.dataset.i18n] !== undefined) el.textContent = t[el.dataset.i18n]; });
  document.querySelectorAll('[data-i18n-html]').forEach(el => { if (t[el.dataset.i18nHtml] !== undefined) el.innerHTML = t[el.dataset.i18nHtml]; });
  for (const [selector, binding] of selectorNodes) {
    if (binding) binding.node.innerHTML = selectorCopy[currentLang]?.[selector] ?? binding.original;
  }
  const [nav, picker, demo, options, workflow, description] = interfaceCopy[currentLang];
  document.querySelector('.header nav').setAttribute('aria-label', nav);
  language.setAttribute('aria-label', picker);
  document.querySelector('.demo').setAttribute('aria-label', demo);
  document.querySelector('.demo-options').setAttribute('aria-label', options);
  document.querySelector('.extras').setAttribute('aria-label', workflow);
  document.querySelector('meta[name="description"]').content = description;
  updateThemeControl();
  document.title = {
    zh: '三语织 · 中日英输入方案（Rime）',
    en: 'Triweave · Chinese, Japanese & English Input for Rime',
    ja: '三語織 · 中国語・日本語・英語の混在入力（Rime）',
  }[currentLang];
  showExample(document.querySelector(`[data-demo="${currentDemo}"]`));
}

function showExample(button) {
  if (!button) return;
  currentDemo = button.dataset.demo;
  const item = examples[currentDemo];
  buttons.forEach(option => option.setAttribute('aria-pressed', String(option === button)));
  keys.replaceChildren(...item.groups.map(group => {
    const key = document.createElement('kbd');
    key.textContent = group;
    return key;
  }));
  output.dataset.specimen = currentDemo;
  const textParts = item.text.map(([lang, text]) => {
    const span = document.createElement('span');
    span.lang = lang;
    span.textContent = text;
    return span;
  });
  if (currentDemo === 'mix') {
    const recipientPhrase = document.createElement('span');
    recipientPhrase.className = 'recipient-phrase';
    recipientPhrase.append(...textParts.splice(2));
    output.replaceChildren(...textParts, document.createElement('wbr'), recipientPhrase);
  } else {
    output.replaceChildren(...textParts);
  }
  scheme.textContent = item.scheme;
  note.textContent = exampleNotes[currentLang][currentDemo === 'mix' ? 'mix' : 'full'];
}

function updateThemeControl() {
  const dark = root.dataset.theme === 'dark';
  const label = dark ? copy[currentLang].themeLight : copy[currentLang].theme;
  themeToggle.setAttribute('aria-label', label);
  document.querySelector('meta[name="theme-color"]').content = dark ? '#191919' : '#fafafa';
}

function applyTheme() {
  root.dataset.theme = chosenTheme || (systemTheme.matches ? 'dark' : 'light');
  updateThemeControl();
}

buttons.forEach(button => button.addEventListener('click', () => showExample(button)));
languageButtons.forEach(button => button.addEventListener('click', () => {
  currentLang = button.dataset.language;
  save('language', currentLang);
  applyCopy();
}));
themeToggle.addEventListener('click', () => {
  chosenTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  save('theme', chosenTheme);
  applyTheme();
});
systemTheme.addEventListener('change', applyTheme);
applyTheme();
applyCopy();
language.closest('.header-tools').hidden = false;
document.querySelector('.demo-options').hidden = false;
