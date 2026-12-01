// Public sources: iamcheyan/rime at 887e3d5bf85aa0320cd6b633cb1534ad59e99887.
// Paths are relative to that commit's repository root. Localized arrays are zh, en, ja.
export default {
  sections: [
    {
      id: 'chinese-model-ab',
      title: ['GPT-2 开关对照', 'GPT-2 off/on comparison', 'GPT-2 オフ／オン比較'],
      note: [
        '项目指南在干净用户库下记录的五组同码首选：左为关闭，右为开启。两边都可能符合输入意图；个人词频可能改变排序。',
        'The project guide records five same-code top-candidate pairs with a clean user dictionary: off on the left, on on the right. Either candidate can be intended, and personal word frequencies may change the ranking.',
        'プロジェクトのガイドが学習履歴のないユーザー辞書で記録した、同じ入力コードの第一候補5組。左がオフ、右がオン。どちらも入力意図に合い得るため、個人の語彙頻度によって順位は変わります。',
      ],
      kind: 'comparison',
      sources: [{ label: 'sbzr_model_guide.md · 直接对比', path: 'documents/sbzr_model_guide.md' }],
      rows: [
        { keys: 'jbds', target: '基本都是', before: '绝不等式', after: '基本都是' },
        { keys: 'rgns', target: '如果你是', before: '如果你说', after: '如果你是' },
        { keys: 'mgrd', target: '每个人都', before: '每个人的', after: '每个人都' },
        { keys: 'sywm', target: '所以我们', before: '属于我们', after: '所以我们' },
        { keys: 'hdrd', target: '很多人都', before: '活动热度', after: '很多人都' },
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
            '指南记录的历史结果：开启时得到参考目标，关闭时首选以「如果你说」开头。',
            'In the guide’s historical result, model-on gave the reference target; model-off ranked a sentence starting with 如果你说 first.',
            'ガイドの過去の結果では、オンで目標文が得られ、オフでは「如果你说」で始まる文が第一候補でした。',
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
