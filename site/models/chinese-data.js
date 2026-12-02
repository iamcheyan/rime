// Historical sources retain the generator's default revision; newer evidence pins its own.
// Paths are relative to the repository root. Localized arrays are zh, en, ja.
export default {
  sections: [
    {
      id: 'chinese-model-ab',
      title: ['同一编码，换前文做开关对照', 'Same code, different context: Nova off/on', '同じコード、違う文脈で Nova を比較'],
      note: [
        '先上屏前文，再输入同一个双拼码 siye。隔离回放中，开启 Nova 后，两组各 6/6 次用空格提交了加粗的目标词。',
        'Commit the prefix, then type the same double-pinyin code, siye. With Nova on, Space committed the bold target in 6/6 isolated replays for each context.',
        '前文を確定してから、同じ双拼コード siye を入力します。隔離した再生テストでは、Nova を有効にすると両例とも6回中6回、Space で太字の語が確定しました。',
      ],
      kind: 'context',
      keyLabel: 'nextCode',
      sources: [
        { label: 'Nova · CONTEXT_RANKING_REPORT.md', path: 'experiments/nova-lm/CONTEXT_RANKING_REPORT.md', revision: 'bb2b7b328fbe5a1932577338736f51dba093d777' },
        { label: 'sbzr_model_guide.md · A/B', path: 'documents/sbzr_model_guide.md', revision: '184acc054b30414c7f714cc6163d16352761a054' },
      ],
      rows: [
        {
          prefix: '她毕业后开始自己的', prefixKeys: 'ta2 biye hb klsi ziji de', keys: 'siye',
          target: '事业', before: '失业', after: '事业', sentence: '她毕业后开始自己的事业。',
          note: [
            '前文键序来自报告。ta2 中的 2 是报告里的选字键，试打时以选到「她」为准。',
            'The prefix sequence comes from the report. The 2 in ta2 selects a candidate in the replay. In your IME, select 她 wherever it appears.',
            '前文のキーは報告書に記載されたものです。ta2 の 2 は再生時の候補選択キーです。手元の IME では「她」を選んでください。',
          ],
        },
        {
          prefix: '登上山顶可以开阔', prefixKeys: 'dgsh sj dy keyi kl ko', keys: 'siye',
          target: '视野', before: '失业', after: '视野', sentence: '登上山顶可以开阔视野。',
          note: [
            '前文按键按「登上／山／顶／可以／开／阔」给出试打分段。报告只列出已确认的前文。',
            'The suggested prefix keys are split as 登上／山／顶／可以／开／阔. The report gives the committed prefix for this case.',
            '前文のキーは「登上／山／顶／可以／开／阔」に分けた練習用です。この例について報告書にあるのは確定済みの前文です。',
          ],
        },
      ],
    },
    {
      id: 'chinese-known-regression',
      title: ['文档中的已知回归', 'Documented known regression', '文書に記載された既知の回帰'],
      note: [
        '目标原文仅取自公开评测任务书；文档未给出实际按键或开关结果。这里按「你／改完／自己／测试／一下」派生练习码，不代表原始输入。',
        'The target comes only from the public evaluation plan, which gives neither the original keystrokes nor off/on results. The practice keys are derived from 你／改完／自己／测试／一下, not copied from the original input.',
        '目標文は公開の評価計画書からのみ引用。実際の打鍵やオン／オフの結果は未掲載です。練習コードは「你／改完／自己／测试／一下」から算出したもので、元の打鍵記録ではありません。',
      ],
      kind: 'practice',
      sources: [
        { label: 'SBZR_LONG_SENTENCE_GOAL.md', path: 'docs/SBZR_LONG_SENTENCE_GOAL.md' },
        { label: 'SBZR code derivation', path: 'scripts/add-shortcut-word.py' },
        { label: 'Public character code table', path: 'resource/常用字双拼拼音.db' },
      ],
      rows: [{ keys: 'niglwjzijicesiyixw', target: '你改完自己测试一下' }],
    },
    {
      id: 'chinese-long-cases',
      title: ['历史长句练习', 'Historical long-sentence practice', '過去の長文練習例'],
      note: [
        '沿用历史回放的按键和参考目标；已排除标为真实用户输入的条目。目标文字不是当前方案的首选或空格上屏保证。',
        'These keys and reference targets come from historical replay fixtures, excluding entries marked as actual user input. A target is not a guarantee of the current top candidate or what Space will commit.',
        '過去の再生テストの入力コードと目標文です。実際のユーザー入力と明記された例は除外しています。現在の第一候補や Space での確定結果を保証するものではありません。',
      ],
      kind: 'practice',
      sources: [
        { label: 'long-cases.tsv', path: 'experiments/nova-lm/long-cases.tsv' },
        { label: 'sbzr_model_guide.md · 长句回归', path: 'documents/sbzr_model_guide.md' },
      ],
      rows: [
        // Skip long-cases.tsv line 1: CHINESE_TYPING_COMPLETE_REPORT.md §3.1 identifies it as actual user input.
        {
          keys: 'wozlxblswdhfni', target: '我在下班路上晚点回复你',
          note: [
            '指南指出，这条主要得益于实验词典新增的短语，关模型也有效。',
            'The guide attributes this mainly to phrases added to the experimental dictionary and notes that it also worked with the model off.',
            'ガイドによると、主に実験用辞書に追加した語句の効果で、モデルをオフにしても有効でした。',
          ],
        },
        {
          keys: 'rgnsdycivjzdkeyicjkksomy', target: '如果你是第一次安装可以参考说明',
          note: [
            '旧指南曾记录开启时命中参考目标、关闭时首选以「如果你说」开头，也记录了后来这一条的首选回退。',
            'The historical guide records an earlier model-on hit and a model-off first candidate starting with 如果你说, followed by a later regression for this case.',
            '旧ガイドには、オンで目標文、オフで「如果你说」から始まる文が第一候補となった記録と、その後の順位低下の両方が掲載されています。',
          ],
        },
        { keys: 'jntmxwbjzihbwomfyiqiqucifj', target: '今天下班之后我们一起去吃饭' },
        { keys: 'zzgewftiwoxdxmqtrfyixwzlhvfuni', target: '这个问题我想先确认一下再回复你' },
        { keys: 'wodasrmytmshwubapzwjfagzni', target: '我打算明天上午把配置文件发给你' },
        { keys: 'xmzlzzgesrfakeyiqxhrriyule', target: '现在这个输入法可以切换日语了' },
        { keys: 'rugogbjmsibljqxmkjcowurizi', target: '如果构建失败就先看错误日志' },
        { keys: 'wojntmwjshhvjwyihbzlkjkj', target: '我今天晚上回家以后再看看' },
        { keys: 'woghclyijybazvxndedlmatvssle', target: '我刚才已经把最新的代码推送了' },
        { keys: 'nixmkjkjxgjlybmzybwfti', target: '你先看看修改记录有没有问题' },
        { keys: 'ciwjwjfjwomfqufujnsjbuba', target: '吃完晚饭我们去附近散步吧' },
      ],
    },
    {
      id: 'chinese-long-holdout',
      title: ['旧留出样本', 'Historical holdout practice', '過去のホールドアウト練習例'],
      note: [
        '旧实验的留出样本，如今仅作练习；按键和目标来自原表，不是新的盲测或开关对照。',
        'Held out in the old experiment and shown here for practice. Keys and targets are from the original TSV, not a new blind test or an off/on comparison.',
        '旧実験のホールドアウト例を練習用に掲載しています。入力コードと目標文は元の表に基づき、新しいブラインド評価やオン／オフ比較ではありません。',
      ],
      kind: 'practice',
      sources: [{ label: 'long-holdout.tsv', path: 'experiments/nova-lm/long-holdout.tsv' }],
      rows: [
        { keys: 'jntmxwwuwomfyiqiqumlcl', target: '今天下午我们一起去买菜' },
        { keys: 'nidkjwyihbgzwofagexcxi', target: '你到家以后给我发个消息' },
        { keys: 'mytmzkshwoykqugssiklhv', target: '明天早上我要去公司开会' },
        { keys: 'woxdbazzgewfjmfhdkzomm', target: '我想把这个文件放到桌面' },
        { keys: 'niybsijmdehwjqgzwodagedmhw', target: '你有时间的话就给我打个电话' },
        { keys: 'jntmwjshybykyiqicuqucifj', target: '今天晚上要不要一起出去吃饭' },
        { keys: 'womfxmjmcawhlolmjxsifbzgch', target: '我们先检查网络连接是否正常' },
        { keys: 'wozotmyijybanagewftijxjtle', target: '我昨天已经把那个问题解决了' },
      ],
    },
    {
      id: 'chinese-authored-chat',
      title: ['自编短句精选', 'Authored short-sentence practice', '書き下ろし短文の練習例'],
      note: [
        '选自项目公开的自编聊天样本，不是聊天记录。按原文的词块派生后连写编码，不打空格；只列参考目标，不列候选排名。',
        'Selected from the project’s public, purpose-written chat examples, not chat logs. Keys are derived from the published chunks and joined without spaces. Only reference targets are shown, not candidate rankings.',
        '会話ログではなく、プロジェクトが公開した書き下ろしの会話例から選びました。原文の区切りごとにコードを求め、空白なしで連結しています。掲載するのは目標文のみで、候補順位ではありません。',
      ],
      kind: 'practice',
      sources: [
        { label: 'chat-short.txt', path: 'experiments/nova-lm/chat-short.txt' },
        { label: 'Authored corpus provenance', path: 'experiments/nova-lm/SBZR_BLIND.md' },
        { label: 'Chunk encoding procedure', path: 'experiments/nova-lm/chat_bench.py' },
        { label: 'SBZR code derivation', path: 'scripts/add-shortcut-word.py' },
        { label: 'Public character code table', path: 'resource/常用字双拼拼音.db' },
      ],
      rows: [
        { keys: 'nijidedlsj', target: '你记得带伞' },
        { keys: 'ningzlsoyibmma', target: '你能再说一遍吗' },
        { keys: 'xmjmcayixwwhlo', target: '先检查一下网络' },
        { keys: 'dgyutylezlzb', target: '等雨停了再走' },
        { keys: 'xmzlkeyicesile', target: '现在可以测试了' },
      ],
    },
  ],
};
