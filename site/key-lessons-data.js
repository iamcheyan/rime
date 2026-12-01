// Word codes are exact rows in sbzr.chrome.extension/dicts/base.dict.yaml
// at iamcheyan/rime 887e3d5bf85aa0320cd6b633cb1534ad59e99887.
// Character codes show the sound pair, without any stroke keys.
export default {
  a: [
    { final: 'a', text: '把', pinyin: 'bǎ', code: 'ba', word: '把手', wordCode: 'basb', sentence: '门上的把手有点松。' },
  ],
  b: [
    { final: 'ou', text: '狗', pinyin: 'gǒu', code: 'gb', word: '小狗', wordCode: 'xcgb', sentence: '小狗在门口等我。' },
  ],
  c: [
    { final: 'iao', text: '桥', pinyin: 'qiáo', code: 'qc', word: '石桥', wordCode: 'siqc', sentence: '村口有一座石桥。' },
  ],
  d: [
    { final: 'iang', text: '香', pinyin: 'xiāng', code: 'xd', word: '香气', wordCode: 'xdqi', sentence: '厨房里飘来面包的香气。' },
    { final: 'uang', text: '光', pinyin: 'guāng', code: 'gd', word: '光线', wordCode: 'gdxm', sentence: '窗边的光线很柔和。' },
  ],
  e: [
    { final: 'e', text: '河', pinyin: 'hé', code: 'he', word: '河流', wordCode: 'helq', sentence: '一条河流穿过小镇。' },
  ],
  f: [
    { final: 'en', text: '门', pinyin: 'mén', code: 'mf', word: '门口', wordCode: 'mfkb', sentence: '我在门口放了一盆花。' },
  ],
  g: [
    { final: 'eng', text: '灯', pinyin: 'dēng', code: 'dg', word: '灯光', wordCode: 'dggd', sentence: '灯光照亮了走廊。' },
    {
      final: 'ueng',
      note: [
        'ueng → G 是理论上的键位。普通话里，这个韵母没有声母时写作 weng，例如“翁”（wēng），不写作 ueng，因此这里不列单字编码。',
        'ueng → G is a theoretical mapping. In Mandarin pinyin this final is written weng when it has no initial, as in 翁 (wēng), not ueng. No character code is shown here.',
        'ueng → G は理論上の割り当てです。普通話のピンインでは、この韻母は声母がないときに ueng ではなく weng と書きます（例：「翁」wēng）。そのため、ここでは単字コードを示しません。',
      ],
    },
  ],
  h: [
    { final: 'ang', text: '糖', pinyin: 'táng', code: 'th', word: '糖果', wordCode: 'thgo', sentence: '桌上有一小碟糖果。' },
  ],
  i: [
    { final: 'i', text: '笔', pinyin: 'bǐ', code: 'bi', word: '笔记', wordCode: 'biji', sentence: '我把笔记夹进书里。' },
  ],
  j: [
    { final: 'an', text: '山', pinyin: 'shān', code: 'sj', word: '山路', wordCode: 'sjlu', sentence: '下过雨，山路有点滑。' },
  ],
  k: [
    { final: 'ao', text: '草', pinyin: 'cǎo', code: 'ck', word: '草地', wordCode: 'ckdi', sentence: '雨后的草地还没干。' },
  ],
  l: [
    { final: 'ai', text: '海', pinyin: 'hǎi', code: 'hl', word: '海边', wordCode: 'hlbm', sentence: '傍晚，我们去海边散步。' },
  ],
  m: [
    { final: 'ian', text: '田', pinyin: 'tián', code: 'tm', word: '田野', wordCode: 'tmye', sentence: '我们沿着小路走过田野。' },
  ],
  n: [
    { final: 'in', text: '心', pinyin: 'xīn', code: 'xn', word: '心情', wordCode: 'xnqy', sentence: '散步回来，我的心情好多了。' },
  ],
  o: [
    { final: 'o', text: '波', pinyin: 'bō', code: 'bo', word: '波浪', wordCode: 'bolh', sentence: '风吹起一层层波浪。' },
    { final: 'uo', text: '火', pinyin: 'huǒ', code: 'ho', word: '火车', wordCode: 'hoce', sentence: '火车慢慢驶进车站。' },
  ],
  p: [
    { final: 'un', text: '春', pinyin: 'chūn', code: 'cp', word: '春风', wordCode: 'cpfg', sentence: '春风吹动了柳枝。' },
    // Pinyin drops the umlaut after j, q, x, and y.
    { final: 'ün', text: '军', pinyin: 'jūn', code: 'jp', word: '军队', wordCode: 'jpdv', sentence: '军队帮村民修好了桥。' },
  ],
  q: [
    { final: 'iu', text: '秋', pinyin: 'qiū', code: 'qq', word: '秋天', wordCode: 'qqtm', sentence: '秋天一到，树叶就黄了。' },
  ],
  r: [
    { final: 'uan', text: '船', pinyin: 'chuán', code: 'cr', word: '船票', wordCode: 'crpc', sentence: '我买了两张船票。' },
    { final: 'üan', text: '全', pinyin: 'quán', code: 'qr', word: '全部', wordCode: 'qrbu', sentence: '这些书我全部看完了。' },
    { final: 'er', text: '儿', pinyin: 'ér', code: 'vr', word: '儿童', wordCode: 'vrts', sentence: '这场演出对儿童免费。' },
  ],
  s: [
    { final: 'ong', text: '钟', pinyin: 'zhōng', code: 'zs', word: '钟声', wordCode: 'zssg', sentence: '钟声从街对面传来。' },
    { final: 'iong', text: '熊', pinyin: 'xióng', code: 'xs', word: '熊猫', wordCode: 'xsmk', sentence: '熊猫抱着竹子慢慢啃。' },
  ],
  t: [
    // The displayed labels ue and üe distinguish two spellings of the same final.
    { final: 'ue', text: '雪', pinyin: 'xuě', code: 'xt', word: '雪花', wordCode: 'xthw', sentence: '几片雪花落在围巾上。' },
    { final: 'üe', text: '略', pinyin: 'lüè', code: 'lt', word: '略微', wordCode: 'ltwz', sentence: '室内的温度略微升高了。' },
  ],
  u: [
    { final: 'u', text: '路', pinyin: 'lù', code: 'lu', word: '路灯', wordCode: 'ludg', sentence: '天刚黑，路灯就亮了。' },
  ],
  v: [
    { final: 'ui', text: '灰', pinyin: 'huī', code: 'hv', word: '灰尘', wordCode: 'hvcf', sentence: '我擦掉了书架上的灰尘。' },
    { final: 'ü', text: '绿', pinyin: 'lǜ', code: 'lv', word: '绿茶', wordCode: 'lvca', sentence: '我泡了一杯绿茶。' },
  ],
  w: [
    { final: 'ia', text: '家', pinyin: 'jiā', code: 'jw', word: '家乡', wordCode: 'jwxd', sentence: '我的家乡有一条小河。' },
    { final: 'ua', text: '花', pinyin: 'huā', code: 'hw', word: '花园', wordCode: 'hwyr', sentence: '花园里的玫瑰开了。' },
  ],
  x: [
    { final: 'ie', text: '蝶', pinyin: 'dié', code: 'dx', word: '蝴蝶', wordCode: 'hudx', sentence: '一只蝴蝶停在花上。' },
  ],
  y: [
    { final: 'uai', text: '快', pinyin: 'kuài', code: 'ky', word: '快乐', wordCode: 'kyle', sentence: '祝你生日快乐！' },
    { final: 'ing', text: '星', pinyin: 'xīng', code: 'xy', word: '星光', wordCode: 'xygd', sentence: '今晚云少，星光很亮。' },
  ],
  z: [
    { final: 'ei', text: '飞', pinyin: 'fēi', code: 'fz', word: '飞机', wordCode: 'fzji', sentence: '一架飞机飞过屋顶。' },
  ],
};
