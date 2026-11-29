# 本地假名汉字解码器对照（未部署）

候选后端：[Setsuna IME](https://github.com/esehehelp/setsuna-ime) v0.3.1 (`dc60ffb1b7ed2b2434b1a831b7e37b850eac0289`)。只使用可独立运行的 `setsuna-engine`，不安装其 Fcitx5 或 Windows 输入法前端，不使用联网改写。引擎接收假名、返回整段转换候选；它不依赖 jaroomaji 已经列出正确候选。

| AJIMEE 无前文、不带标点，100 条 | 首选 | 前六 | 耗时 P95 |
| --- | ---: | ---: | ---: |
| Jaroomaji | 6 | 6 | 1.39 ms（逐键，含 Rime） |
| Cymbidium-v1.2-xsmall int8 | 84 | 92 | 12.77 ms（完整读音，纯推理） |
| Diphylleia-v1.0-flash int8 | 86 | 94 | 54.33 ms（完整读音，纯推理） |

Cymbidium 用原标点为 89/100 首选；标点输入不同，不能直接对照第一行。Setsuna 自带 `day` / `long` 套件逐键 harness 对照：89/100、56/60，服务端请求 P95 4.5 ms。该套件来自后端项目，不能算独立发布验收；纯推理和请求耗时也不是接入后的逐键延迟。

复现：先按外部仓库指定 revision 构建 `cargo build --locked --release -p setsuna-engine -p setsuna-bench`；用该 revision 的 `crates/linux/fetch-model.sh --cache-dir <实验目录>` 获取校验过的 int8 权重及 manifest，运行 `setsuna_probe.py <setsuna-engine> <manifest> <evaluation_items.json>`。可传 `--keep-punctuation`。模型与第三方语料不入仓。

## 搜索宽度与前文对照

Cymbidium int8 的搜索宽度 8、20、32、48 在相同 100 条无前文样本均为 84/100 首选，在相同 100 条提供左文的样本均为 81/100。宽度 8 接入 Rime 后，外部诊断短句仍为 141/200，长段仍为 46/69，逐键 P95 分别为 5.46 和 12.89 ms；没有准确率收益。默认宽度保持不变。

对有左文且至少 14 假名的 70 个片段，独立引擎无标点无前文为 49/70；只保留标点为 51/70；只提供前文为 55/70；两者都用为 57/70，最后一种的引擎 P95 为 25.02 ms。这里不是逐键，也不等同于 Rime 69 条（有一条无法转写）。可用 `setsuna_probe.py --context-rows --min-kana 14` 加 `--keep-punctuation` / `--feed-context` 复测。即使提供了基准前文和标点，首选仍不达标。

## 双模型候选融合（不接入）

`fusion_probe.py ENGINE CYMBIDIUM_MANIFEST DIPHYLLEIA_MANIFEST AJIMEE_JSON` 在同一批样本对照两个本地模型。固定倒数排名融合，不使用标准答案选择候选。`--context-rows --context` 对照数据集提供前文的另一组（跳过 1 条不支持的罗马字转写）。

| 开发用诊断 | Cymbidium 首选 / 前六 | Diphylleia 首选 / 前六 | 等权融合首选 / 前六 | 理想情况下任选一边的首选 / 前六合集 |
| --- | ---: | ---: | ---: | ---: |
| 无前文 100 条 | 84 / 92 | 86 / 94 | 86 / 95 | 88 / 95 |
| 有前文 99 条 | 80 / 90 | 74 / 90 | 81 / 93 | 82 / 94 |

两模型各取前 20 再求并集，覆盖率分别为 98/100 和 94/99；这是有标准答案才能测出的候选覆盖上限，不是可实现的首选成绩。慢模型单独的推理 P95 分别为 53.79 和 50.09 ms，已超过整套逐键 20 ms 的预算。即使知道该选哪一个模型的首选，也不够。因此不把双模型融合接入逐键路径。下一步先测快模型前六候选的轻量重排；前六仍无正解的例子单独修候选生成。上述数字不是最终验收。

## 字符三元重排（不接入）

`ngram_probe.py ENGINE MANIFEST GSD_TRAIN GSD_DEV AJIMEE_JSON` 用 SudachiPy（与 `sample_external.py` 同一环境）构造开发读音。训练仅使用 [UD Japanese-GSD r2.17](https://github.com/UniversalDependencies/UD_Japanese-GSD/tree/0f221451aaee08fa03949888ab9d37d0c929299b) 的 7,050 条 train 文本，权重只在 dev 上选，AJIMEE 不用于选权重。原始语料不入仓。对快模型前六个候选，加上插值平滑的字符一至三元对数概率。

GSD 开发集 390 条（自动读音，非正式验收）：基础首选 186，最佳权重 0.05 得 188，前六覆盖 230。固定该权重后，AJIMEE 两个 100 条分组（均未送模型前文）分别保持 84 和 71，未见净收益，前六覆盖分别为 92 和 88。额外六候选打分 P95 约 0.40–0.42 ms。速度足够，但不改善首选，不安装到 Rime。

## 按分句边界补候选（不接入）

`split_probe.py ENGINE MANIFEST AJIMEE_JSON` 从模型给出的假名对齐中寻找可信分句边界，保留候选前半句，带着这个前文重解后半句。用 `--prefix-candidates 3` 从前三个整句候选取边界，`--context-rows` 切换数据分组（两组均不给模型原文前文）。每个整句候选最多两处边界，不在共用读音位置的字符之间切开。

两组各 100 条；前三候选分别触发 33 和 29 次补解。补解后三个后缀候选与原六候选合并，覆盖仍为 92/100 和 88/100，未找回任何原前 20 没有的答案。直接选最中心分句的首选，结果是 84/100 和 70/100（原为 84/100 和 71/100）；额外推理 P95 为 12.29 和 16.43 ms，不计整句首轮推理。这只排除了此种复用现有前缀的办法，不能推出所有分句方法都无效。

## 独立词典解码对照（Mozc，不安装）

`mozc_probe.py HELPER --tsv DATA --rime-audit REPORT --suite daily|long` 用 Mozc 2.30.5544.102 的 Emacs helper 在临时用户目录逐键转换，读取按空格后全部文节的首选组合，而非只读焦点词。每句新建会话，无历史；不注册桌面输入法。此对照使用与 Rime 相同的罗马字串，两个引擎的罗马字解析不保证完全一致。

| 诊断集 | Rime 快模型首选 | Mozc 首选 | Mozc 首选补回 Rime 前30缺项 | Rime 前30＋Mozc 首选覆盖上限 |
| --- | ---: | ---: | ---: | ---: |
| 短句 200 | 141 | 111 | 6 | 170 |
| 长段 69 | 46 | 25 | 1 | 59 |

同一公开 AJIMEE 无前文集 Mozc 首选 56/100。仅加入 Mozc 首选不能达标。进一步用 `--segment-limit 9 --combo-budget 96` 读取各文节前九个条目中的单文节候选，按文节候选名次之和搜索最多 96 个组合、最多替换两个文节；另外保留单文节替换。分数不使用参考答案。

| 诊断集 | Rime 前30＋Mozc 单文节替换覆盖 | 加最多两个文节的组合覆盖 | 固定一致性规则首选（原 Rime 首选） |
| --- | ---: | ---: | ---: |
| 短句 200 | 186 | 193 | 139（141） |
| 长段 69 | 61 | 63 | 45（46） |

覆盖是事后拿参考答案查候选，不代表可实现的首选。固定规则只在 Mozc 不支持 Rime 首选、且 Mozc 首选恰在 Rime 第 2–3 名时提位，结果反而退步。此处未测双后端逐键耗时，不安装。进一步用 `hybrid_rank_probe.py ENGINE MANIFEST MOZC_HELPER GSD_TRAIN GSD_DEV EXTERNAL_DIR PROJECTION_TRACE` 检查学习式排序。字符模型仅用 GSD train；对 GSD dev 自动转写，按按键串哈希分成 229 条训练、78 条调强度，诊断集不参与拟合。`PROJECTION_TRACE` 是隔离滤镜逐行打印的 `reading<TAB>按键<TAB>投影假名`。

| 外部诊断 | 快模型首选 | 学习式混排首选 | 合并覆盖 |
| --- | ---: | ---: | ---: |
| 短句 200 | 141 | 129 | 193 |
| 长段 69 | 48 | 44 | 65 |

此处基础分数来自直接给快模型完整假名，不通过逐键超时回退，所以长段基线不同于 Rime 的 46/69。调强度的数据选出了 0（保留原顺序；最低非零权重打平），不部署。特征提取 P95 约为 4.68/14.98 ms，不含任何双后端调用，不可作为逐键延迟。

### 用同一个模型给外部候选打分

把 `ctc_score_probe.rs` 复制到 Setsuna 的 `crates/engine/examples/`，运行 `cargo build --offline --release -p setsuna-engine --example ctc_score_probe`。给 `hybrid_rank_probe.py` 加 `--ctc-scorer <ctc_score_probe>`：用 Cymbidium 对同一输入的 Setsuna＋Mozc 整句候选计算 CTC 对齐总概率，再选分数最高者，不用参考答案评分。

短句 141/200 → 141/200，无新增也无退步；长段 48/69 → 49/69，新增 1 条、无退步。额外评分 P95 分两次运行分别约 4.9–5.4 ms 和 15.4–20.4 ms，不含原解码、Mozc 候选生成或 Rime。这个结果排除了直接用同一 CTC 概率重排整个候选池作为发布方案，仍需更强的解码或更贴近日语上下文的评分。

## Edge-33M 独立解码对照（不接入）

额外测试 [kanakanji-edge-33m](https://huggingface.co/yuuki14202028/kanakanji-edge-33m) `da588df2db17e5ab69316986823806ec5f911450` 的 Q8_0 权重，SHA-256 `924b1a0e2b95a17208366048071b9fd259364f24fbc6090f0e4fd680f8bdb146`。用 llama.cpp 9190 在 CPU 上运行，绑定本机 `127.0.0.1`，测试退出后关闭服务，不注册输入法。以 `--no-ui -ngl 0 -c 512 -np 1 -t 2` 启动临时服务，使用 `edge_probe.py AJIMEE_JSON --port PORT`；另一分组加 `--context-rows --feed-context`。探针检查三个模型控制词的 token ID，直接给模型完整片假名，不经过 Rime，也不把网络往返计入推理计时。

去标点的无前文组首选 82/100；另一组给参考前文，首选 77/99（1 条不支持转写）。同口径的 Cymbidium 为 84/100 和 80/99。Edge 两组均完整生成至 EOS，CPU 单次整段推理 P95 分别为 1537 和 1608 ms；统计包括提示词处理及逐 token 生成。这是该机此次运行的测量，不是逐键延迟，也不代表所有设备。此次测量既没有准确率优势，也远超逐键预算，不接入。

## Aster ONNX 对照（不接入）

[Aster v1.2 small](https://huggingface.co/esehe/Aster-v1.2-small) revision `3de113b053d4fc45ebd71289839d965575c2fc63`，int8 ONNX 的 SHA-256 为 `7700c8106962d1fc0b48ee33bcda7a6cfbc507d0da919e99af1a6c645373db11`。隔离环境使用 ONNX Runtime 1.24.4 CPU，两线程；`aster_probe.py MANIFEST AJIMEE_JSON` 测去标点无前文分组，加 `--context` 测提供参考前文的另一组。`--greedy` 不跑前缀束搜索。探针不执行上游文件中的代码，不接 Rime。

| 分组 | Aster 首选（贪心和束搜索相同） | Aster 束搜索前六 | Cymbidium 首选 | Aster ONNX 前向 P95（束搜索运行） |
| --- | ---: | ---: | ---: | ---: |
| 无前文 | 75/100 | 93/100 | 84/100 | 14.74 ms |
| 有参考前文 | 68/99 | 85/99 | 80/99 | 19.21 ms |

Python 束搜索另需 76.02 / 112.77 ms（P95），不可用来估算原生实现耗时。贪心省去这项开销但没有首选优势。CTC 解码对小型输入的枚举结果通过单元测试。这只是公开诊断，不是发布验收，暂不集成。

## Bletilla ONNX 对照（不接入）

[Bletilla v0.1 small](https://huggingface.co/esehe/Bletilla-v0.1-small) revision `8cb28c50abe4b046958c155223aff83b8a6683dd`。ONNX SHA-256 `2424da819ac2377ce336a631bee8ea79c86acd151ae3d2b37ae94da5fe653d3b`，字对及单词重排表 SHA-256 分别为 `b781f34fcb598244f8230bae80c5bea996b8d37a0fabffab0254e8b497c94976`、`ed56c407ad4512954dee62b5b122901b1194272d32e39643f8b895adec27d110`。

普通 ONNX Runtime 不能加载 `neo_ime` 自定义算子，当前 Setsuna 又只加载原生权重。因此在独立目录构建上游 `3521f51cae325e97e86de1fa9764bf014b8a2636` 的 `setsuna-engine`，用其注册的自定义算子、ONNX Runtime 1.24.4 CPU 及 manifest 默认排序表，才运行成功。可用 `SETSUNA_ORT_DYLIB=/path/to/libonnxruntime.so python3 setsuna_probe.py ENGINE MANIFEST AJIMEE_JSON` 复跑。

| 分组（去标点） | Bletilla 首选 / 前六 / 前20 | 引擎 P95 |
| --- | ---: | ---: |
| 无前文 100 条 | 81 / 93 / 95 | 452 ms |
| 有参考前文 100 条 | 71 / 87 / 89 | 574 ms |

无前文同样本 Cymbidium 首选 84/100。Bletilla 在这组前20比 Cymbidium 多覆盖 2 条，但首选更差；仅完整读音解码已远超预算，不接入逐键流程。这不是正式验收，也不代表其他运行时或硬件。

## Zenz v3.2 xsmall 独立转换（不接入）

[Zenz v3.2 xsmall Q5_K_M](https://huggingface.co/Miwa-Keita/zenz-v3.2-xsmall-gguf) revision `42cab8392a3727d1cf80932cf2275b7d523fbb9f`，GGUF SHA-256 `00c64b3d318045a708d0cad5434faccab10f5481a49e6362864551fd0995fa58`。本机标准 llama.cpp 不识别其日文预分词器；用 [azooKey 的 fork](https://github.com/azooKey/llama.cpp) `88b97a47dc7f5892e2d5a6856fbe9cfe237f9e5c` 构建临时 CPU server，绑定回环地址。`edge_probe.py --zenz-v3` 使用 azooKey v3 提示格式并检查控制标记转写。这里只测裸模型贪心，不等于 azooKey 完整的词典约束解码。

AJIMEE 去标点组：无前文 68/100，整段 CPU 推理 P95 93.63 ms；提供参考前文的另一组 66/99，P95 109.04 ms。第一组 1 条未在生成预算内达到 EOS。首选与延迟均无优势，没有接入 Rime。实验结束后关闭了临时服务。

## EncDec-35M 独立转换（不接入）

[EncDec-35M](https://huggingface.co/yuuki14202028/kanakanji-encdec-35m) revision `865fe24f5dc2e318e0e684f6e9a220b1cbe3ce4b`。`encdec_probe.py MODEL_DIR RIME_DIAGNOSTIC_JSON READING_TRACE` 在隔离环境用该 revision 的模型代码和 tokenizer，校验 safetensors 哈希，先验证 `ニホンゴ` → `日本語`，再用同一批 Rime 投影假名做无前文贪心转换。环境为 PyTorch 2.10.0 CPU、safetensors 0.8.0、tokenizers 0.23.3，两个推理线程；脚本会导入 `MODEL_DIR` 下的 Python 源码，只能对已审查的信任目录运行。

短句首选 181/205（当前基线 185，改对 7、改错 11），长段 30/60（基线 34，改对 5、改错 9）；所有生成均到达 EOS。单次整段转换 P95 分别为 131.02 和 251.68 ms，不经过 Rime。该结果只评价此权重和 CPU 运行路径；准确率与速度均无替换优势，不接入。它有少量独立正确答案，但这不表示组合后就能可靠挑中正解。

### EncDec 教师强制候选评分（不接入）

`encdec_probe.py MODEL_DIR ENGINE_ONLY_REPORT TRACE --rerank conditional --depth 4` 将快模型前四条完整候选一批送入 EncDec，累计包含 EOS 的逐 token 条件对数概率。`--rerank pure-lm` 关闭读音交叉注意力，只按句内语言概率评分。报告需带 `engine_only: true`，不能把 Rime 局部回退候选作为整句。合成探针确认两种模式下「日本語」分数高于「二本語」。

同一冻结诊断集：条件评分首选 184/205、32/60（基线 185/205、34/60），新增 5/3、退步 6/5；纯语言评分为 179/205、31/60，新增 9/5、退步 15/8。四候选批评分 P95 分别为条件 48.24/70.57 ms、纯语言 42.80/65.16 ms，不含候选生成或 Rime。评分比贪心生成更快，但准确率退步且不满足逐键预算，不接入。

## Setsuna 官方读音词典与连词成本（不接入）

取上游目录固定的 `esehe/setsuna-ime-dict@a211a4a57a589eb3ef1404a4a4863c755702f1e3` 的 `lexicon-v2.lexicon`，SHA-256 `d7148093f33c1ebd4dcd84ee411a8b38287e439d2dd4d91b6c9506d4edea0da8`。先在上游 harness 给 day/long 开词典：100/60 条首选仍为 89/56，与未加载相同。检查实现发现上游默认显式保护模型首选，词典主要补充及排序后面的候选，因此相同不是词典未工作。

再绕开这层首选保护，用原生 `Lexicon::cost` 对快模型前六完整候选求词和连接成本。将 `lexicon_score_probe.rs` 复制到 Setsuna `crates/ime-core/examples/`，构建 `cargo build --offline --release -p setsuna-core --example lexicon_score_probe`，用 `lexicon_rank_probe.py ENGINE MANIFEST SCORER LEXICON REPORT TRACE` 对照（仍为诊断权重扫描，非发布验收）。

冻结短句基线 185/205，词典权重 0.05/0.1/0.2/0.4/0.8 时为 183/185/184/184/182；长段基线 34/60，依次为 33/32/32/31/30。词典成本计算 P95 约 0.45 ms 和 1.12 ms，不含模型及 Rime。这一带读音和词连接的词典约束没有提高长段首选，不移除原型的保护规则、不接入日用。

## 扩大独立字符统计语料（不接入）

`large_ngram_probe.py CORPUS GSD_DEV ENGINE MANIFEST COMBINED_REFERENCES TRACE AJIMEE_JSON` 用固定的 Tatoeba 快照训练平滑字符四元模型；显式排除 GSD dev 文本、当前诊断所有参考写法、AJIMEE 所有参考与原文，参数只在 GSD dev 自动读音的 390 条上选择。第三方文本和模型计数不进仓库；`COMBINED_REFERENCES` 默认前 205 为短句，后面为长段，可用 `--daily-count` 指定分界。

共 248,098 条独立文本、2,008,838 个不同的 1–4 元统计。开发集从 186/390 到 187/390，选中权重 0.1；固定该权重后的短句 185/205 → 186/205，长段 34/60 → 34/60。六候选额外排序 P95 为 0.27/0.48 ms，不含解码或 Rime。扩大语料仍无长段首选收益，不接入。这不证明所有字符语言模型都无效，只排除此快照、阶数和平滑办法。

## 超时结果的精确匹配轮询

v2 复测曾有一轮长文从 53 降为 51；连续两轮又恢复 53，提示超时回退导致不稳定，但尚未证明当轮每条失败的全部原因。原滤镜把超时的 nil 缓存到读音改变，之后重绘也不重取。本轮添加 `poll`：单次按键最多仍等 15 ms，重复渲染只查精确读音＋前文的最近一条结果，不再等、不重发。后台测试验证迟到结果不可用于其他读音或上下文，句柄析构时正确退出。

隔离 v2 全集连跑两次均 195/200、53/60，逐键 P95 分别为短句 4.10/4.00 ms、长文 8.36/8.34 ms，首选 260 条完全一致。该改动仅修重绘获取结果路径，不修仍存在的同音歧义；未达到发布门槛，不部署。首次回放已消耗这批样本的独立性，后续调试结果不得作为新的盲测成绩。

## 规范词形与词性二元统计（不接入）

`word_ngram_probe.py CORPUS GSD_DEV ENGINE MANIFEST REPORT TRACE AJIMEE EXCLUDED_REFERENCES` 按 Sudachi 规范词形和词性构造词二元、词性二元模型。语料沿用固定 Tatoeba 快照，按句子 ID 哈希取 50,000 条，排除 GSD 开发文本、当前报告参考、旧诊断参考及 AJIMEE 原文／参考；同音但不同意义的规范词形不合并。参数只在独立 GSD dev 390 条上选。

开发集首选从 186/390 到 187/390，选中仅词性权重 0.1、词形权重 0。固定参数后，v2 短句仍 195/200、长文仍 53/60，额外六候选特征打分 P95 分别 0.29 和 0.45 ms（不含模型及 Rime）。词法信息在这组 v2 未带来首选收益，不接入。对同一开发集继续做参数研究会消耗其独立性，不能作最终验收。

### 内容词间隔关联（不接入）

`word_ngram_probe.py` 增加 `--skip-window 2|4 --train-limit 240000`：只选名词、动词、形容词的规范词形，在前 2/4 个内容词窗口计算超出 unigram 先验的关联强度，用于比较同音但语义不同的候选。规范词形不按读音合并。语料仍排除既知诊断参考和 GSD dev，24 万句、36,076 个词，参数仍只在 GSD dev 选。

两种窗口在开发集均只从 186/390 到 187/390，选中关联权重 1。v2 首选均保持 195/200 和 53/60，额外六候选打分 P95 为 0.22–0.23 ms / 0.36–0.46 ms，不含 Rime 和解码。明确排除这种局部统计关联作为日用修复，不继续在 v2 上增补手写关联规则。

## azooKey 完整转换器（未接入 Rime）

上游 `fddde10d346ed13b4ae0058327be38e8b26c8900`，字典子模块 `b96b78357d5697eea1809850aad0a8032995aa65`、emoji 子模块 `67b822603391b01238d7b80b8b61b63f966cf357`。在 rootless Podman 的 Swift 6.1.3 容器中构建 CliTool（镜像 digest `sha256:b4faae2c164ede53a1ce8014fe014a1f9b9511bf053b9cd1fcf5f9e9a5332aca`），未安装系统输入法或变更系统配置。宿主工具链只有 Swift 5.10，不能直接构建其 Swift 6.1 包。容器需命令行 `--storage-opt overlay.ignore_chown_errors=true` 才能在当前单 UID 映射下加载镜像；未修改 subuid/subgid。

`azookey_probe.py export NEW_JSON` 导出已冻结的 v2 明确假名与参考，不改答案。运行 `CliTool evaluate INPUT --prediction_mode disabled --config_typo_mode off --only_whole_conversion --output OUTPUT`；纯词典首选 164/200、42/60，前六 197/200、53/60。

完整 ZenzaiCPU 使用之前固定的 azooKey llama.cpp fork，在同一容器内构建共享库，避免宿主 glibc 的 ABI 混用。Swift 加 `--traits ZenzaiCPU -Xlinker -lggml -Xlinker -lggml-base`；评测加 `--zenz /model/model.gguf --zenz_v3`。用 Zenz 3.2 xsmall Q5_K_M，v2 首选 190/200、52/60，前六 195/200、54/60，总转换时间 14.90 秒。用 `azookey_probe.py score INPUT OUTPUT` 检查结果与输入完全配对。没有测逐键 P95，不能以平均时间代替；准确率仍未达长文门槛，没有接入或部署。这批样本已是诊断用途，不能把这次换后端评测作为独立最终验收。

### 完整 Zenzai 候选搜索对照（不接入）

同一输入加 `--config_zenzai_rich_n_best` 时，长文前六覆盖从 54/60 升到 58/60，但首选仍 52/60，短句首选仍 190/200。内部 `--config_n_best` 从 10 到 30 后无变化。限制 `--config_zenzai_inference_limit 1` 的首选降为 184/200、48/60；限制为 3 恢复 190/200、52/60，仍未达长文门槛。

为了避免拿平均时间代替延迟，在隔离 Swift `EvaluateCommand.swift` 中给每个 `requestCandidates` 调用前后的原有计时附加 `FileHandle.standardError.write(Data("case-ms\\t\\(elapsed * 1000)\\n".utf8))`。rich_n_best 的 260 条重跑仍 190/200、52/60，完整转换的逐条 P95 为 100.59 ms（短句）、183.26 ms（长文），不包含容器启动但也不是增量逐键延迟。用 `azookey_probe.py score INPUT OUTPUT --timing-log LOG` 检查计时行数和分组。即使前六覆盖充分，这组搜索仍无法把正解稳定提到首选，不接入 Rime。

### 完整 Zenzai 换用 small 模型（不接入）

保持词典、Swift 容器和搜索实现不变，换为 `Miwa-Keita/zenz-v3.2-small-gguf@ef3e66e3665fe6a19598e6578e9b88a994b647fd` 的 Q5_K_M，SHA-256 `29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673`。在完整转换器挂载该模型后：rich_n_best 首选 192/200、53/60，前六 196/200、56/60，完整转换 P95 77.76/172.64 ms。对照 xsmall rich 的 190/200、52/60，短句改对 5、改错 3；长文改对 2、改错 1。用 `azookey_probe.py score INPUT RESULT --baseline PREVIOUS_RESULT --timing-log LOG` 可检查配对增减。

标准搜索和 inference_limit=3 均保持 192/200、53/60，标准搜索完整转换 P95 72.49/129.91 ms。测量不是增量逐键延迟，且长文准确率未达门槛，不接 Rime，也不把这些用于比较过配置的 v2 结果当作新独立验收。

### 完整转换器增量假名路径抽测

对固定 azooKey 提交应用 `azookey-incremental.patch`，再按前述方式构建 CliTool，可用 `--incremental_probe` 每插入一个假名字符就请求候选，保留同句内部缓存，句间 `stopComposition`。这不是 Rime 罗马字逐键路径，但能检查完整转换器的缓存收益；不修改实际方案。用 v2 前 10 条短句、前 10 条长段，共 496 次假名插入，不删错例也不额外选词。`azookey_probe.py score INPUT RESULT --incremental-log LOG` 校验计时数量与全部 query 长度一致。

xsmall 首选 10/10、8/10，增量假名 P95 58.80/47.93 ms；small 首选 10/10、9/10，P95 16.07/32.75 ms。两次进程首个假名为 48.09/41.55 ms。small 在这个小样本的增量缓存较有效，但长段仍过预算，且 10 条不能替代完整独立 200/60 验收，不接 Rime。

### 增量调用上限与线程数（未接入）

固定 small 模型、同样 20 条初探样本，`inference_limit` 为 1/2/3 的首选均为短句 10/10、长文 9/10；P95 为短句 14.40/16.29/17.09 ms、长文 31.18/33.23/32.67 ms。设置调用上限为 1 后，实验补丁允许 `JP_PROBE_THREADS=1..8`，1/2/4 线程的长文假名增量 P95 为 126.65/68.68/44.76 ms，没有改善。

随后固定 8 线程、inference_limit=1 对完整 v2 的 200/60 条输入做增量假名回放：首选 192/200、53/60；该限制下原生返回候选首屏也为 192/200、53/60。短句／长文假名增量 P95 为 40.33/31.19 ms，首个假名 82.40 ms。小样本短句低于 20 ms 不能外推到全量。这个计时仍不是 Rime 罗马字逐键；当前长文准确率和增量延迟都不够，不接入。实验结束后无容器留在运行。

## 合并同词不同写法的模型概率（不接入）

`lexeme_mass_probe.py ENGINE MANIFEST GSD_DEV REPORT TRACE` 将前 20 个完整候选按保守词法签名分组：规范词形、读音、词性及活用全部一致才合并，对每组独立候选的概率作 logsumexp，再取组内最高分写法。未知词各自独立，重复字符串不重复计数；不把「機械／機会」或「移す／写す」合并，不用参考答案选组。

独立 GSD dev 390 条保持 186/390、零增减；v2 保持短句 195/200、长文 53/60、零增减。词法分组额外 P95 分别约 0.50/1.03 ms，不含模型及 Rime。这个办法没能改变错误的最高概率词义，不接入。

## 保护依赖打包与中文隔离验证

构建脚本补入 `verb_anchor.lua`，与主滤镜、两份动态库一起记录 4 个运行时文件哈希，防止只复制主滤镜而漏掉可选保护模块。已从固定源码重建并逐项验哈希，未部署。`check_chinese_isolation.py REPLAY BASE_SANDBOX MODIFIED_SANDBOX SHARED` 对两个中文方案各比较 22 个候选列表，且中间经过日语往返；两个镜像的中文候选和快捷切换完全一致。检查只涉及固定探针，不等于完整中文盲测。

重建包在隔离 Diphylleia＋前缀保护下重跑 v2，短句保持 192/200，长段两次分别 53/60 和 52/60，长段逐键 P95 11.42–11.86 ms。早先同配置的 54/60 并非可稳定复现的发布成绩，超时／调度回退仍需定位。现有语义回归通过，但严格 104 项仍有リンゴ参考写法一项不匹配。不推送、不部署，不据单次过线宣布完成。

### 同一重建包的逐键节奏对照

重新编译 `experiments/nova-lm/replay.c`，用 `RIME_REPLAY_INTERKEY_MS=0` 或 `8` 对同一重建包、同一 v2 沙箱回放。间隔只在同一条输入的按键之间施加，不计入逐键处理时间，也不等待最后一键之后的后台结果。未设置该变量时保持原来行为。

| 送键间隔 | 短句首选（两次） | 长文首选（两次） | 长文逐键 P95 |
|---|---|---|---|
| 0 ms | 192/200、192/200 | 54/60、52/60 | 12.02–13.29 ms |
| 8 ms | 192/200、192/200 | 37/60、49/60 | 13.74–16.60 ms |

与 0 ms 的 54/60 那次相比，8 ms 的 37/60 那次丢掉的 17 个正确候选全都不在前 30，并非只在候选间换了排序。同一包也能跑出 54/60，因此不能把差异归因于重建产物本身；留出短间隔也没有解决问题。下一步在桥接层分别计数忙碌跳过、请求过期与推理超时，以区分候选缺失的原因。该对照不是独立验收，不部署。

### 桥接追踪：长文候选在末键超时后缺失

用 `RIME_SETSUNA_TRACE=1 RIME_REPLAY_KEY_TIMES=1` 直接运行回放器（stderr 留在沙箱外的诊断目录）。桥接仅写 `jp-worker` 事件类型，不写读音、候选正文或已提交上下文；默认关闭。`deadline` 是调用方实际等待超限，`late-result` 是工作线程在期限后仍产出了非空结果，两者可能对应同一请求，不应相加。

同一追踪包的 v2 全量回放：不加间隔时短句 192/200、长文 54/60，逐键 P95 6.28/12.33 ms；8 ms 间隔时 192/200、41/60，P95 7.42/15.13 ms。桥接期限超限由 3 次增至 53 次，迟到结果由 2 次增至 53 次；两次均无忙碌跳过或开始前过期。8 ms 那次相对无间隔失去首选的 13 段，全部在末键记录到 `deadline`，且正确答案全部从前 30 消失。这把该轮失分定位到末键的 15 ms 等待上限，不表示已经解释调度或推理本身为何变慢。记录带有追踪开销，不能充当发布计时。下一步应测试如何在逐键预算内避免末键回退，并用未启用追踪的构建复核。

### HX90 本机 CPU 构建对照

`build_setsuna_bridge.py --native-cpu` 为本机构建加入 `-C target-cpu=native`，默认不启用；收据记录编译器与 Rust flags。本机专用产物不能作为可跨机器分发的默认包。

15 ms 等待不变、追踪关闭、8 ms 键间隔，同一 v2 诊断集：本机构建两次均为短句 192/200、长文分别 54/60、53/60，逐键 P95 分别 5.56/11.96 和 5.67/11.73 ms；同轮通用包为 192/200、54/60，P95 7.66/11.77 ms。本机构建在这几次运行的短句 P95 更低，长文 P95 基本相同，不能证明减少了末键回退，不作为发布默认选项。既有回归仍为 103/104（仅「リンゴ」表记参考不一致）。

### 桥接等待上限 15 / 18 ms 对照

通用重建包增加进程局部实验变量 `RIME_SETSUNA_WAIT_MS`，仅接受 15–18 ms，默认及无效值仍用 15 ms；不修改日用配置。关闭追踪、冻结 v2 短句/长文逐键回放：

| 等待上限 / 键间隔 | 短句首选 / P95 | 长文首选 / P95 |
|---|---|---|
| 15 / 8 ms | 192/200 / 5.90 ms | 54/60 / 11.65 ms |
| 18 / 8 ms | 192/200 / 6.49 ms | 54/60 / 13.08 ms |
| 18 / 0 ms | 192/200 / 6.97 ms | 54/60 / 12.38 ms |

8 ms 配对的 260 条首选文本完全相同；此次没有观察到扩大预算所带来的准确率收益，也没有证明低速环境下的稳定性。不改默认值。3 项 Rust 测试、50 项 Python 测试、旧基线 104 项回归均通过；实验包严格回归仍是 103/104（リンゴ写法）。

## 人工标注边界的分段上限

对公开 JWTD v2 中 32 条带人工 `splitted_input_for_limited_input_length` 的样本做诊断：整句转换首选 **22/32**；按人工边界逐段转换并拼接，空上下文和生成上下文都为 **24/32**，各自净增 5、回退 3。空上下文连续推理 P95 **18.391 ms**，生成上下文 P95 **33.133 ms**；不含 Rime 逐键、Lua 和候选交付。另有 1 条边界与整句读音不一致而跳过。

这说明可靠边界确实能改善一部分整句错误，但两次或多次推理容易超出逐键预算，而且存在回退；不能直接接入 Rime。下一步若继续分段，应使用预计算/轻量边界与严格超时回退，并在独立长句集上验证，不把人工参考边界写成生产整句规则。

### 前三候选边界探针

在公开 JWTD 100 条压力集上，用 `split_probe.py --prefix-candidates 1/3` 比较从首选或前三候选提取边界。两档基线均为首选 84/100、前六 92/100、前20 93/100；首选都没有提升，合并覆盖反而为 92/100，未超过原前20；额外后缀推理 P95 为 11.49/12.32 ms。把边界来源从首选扩展到前三没有新增可交付正确答案，停止继续扩大该规则。

### 其他本地模型候选生成可运行性

检查了本地已有的 Aster 和 Bletilla manifest，尝试直接用当前 `setsuna-engine daemon` 对 5 个模型级缺口生成候选。两者都在模型加载阶段失败：manifest 没有 proposal.native 所需的自有 encoder 权重，当前引擎不运行 ONNX graph，模型包不完整。因此本轮没有生成候选，也没有将失败当作准确率结果；需要重新获取与固定版本匹配的完整模型包或专用运行时。

## 隔离的 Rime 原型

`setsuna_filter.lua` 用 `translator/preedit_format` 转换罗马字，调用本地 Lua 模块提供至多六个整句候选。保留首位简码和学习词条、原有 Rime 候选；短码、未完音节、ASCII 和缺模块时走原路径。当前在进程内用单个工作线程推理。每键最多等待 15 ms（不含 Rime 本身的处理及系统调度）；超时或线程忙时立刻走原候选，不积压请求。后台只保留最近一条已完成结果，后续渲染可无等待轮询；只有读音与前文完全相同时才可取回，绝不把上一条迟到结果用于新输入。首次加载仍是同步的，关闭 Lua 模块时也会等待正在运行的推理收尾；尚无跨平台发布包。

现在可用 `build_setsuna_bridge.py SETSUNA_CHECKOUT LUA_INCLUDE LUA_LIBRARY NEW_OUTPUT` 自动构建隔离的 Linux 包。脚本从指定固定提交导出全新源码，不读工作树的未提交改动；校验除新增桥接 crate 外原 Cargo 依赖锁定版本与 checksum 未变，跑后台线程测试，拷贝 Rust / Lua 动态库、滤镜、授权声明，并输出来源和文件 SHA-256。Lua 库必须匹配 librime-lua ABI；不会下载模型、部署或切换输入法。包用 `$ORIGIN` 查找相邻 Rust 库，已实际改目录名后验证加载，104 项回归通过；v2 回放仍为 195/200、53/60，短句／长文逐键 P95 为 4.12/8.38 ms，尚未达发布条件。包只在本机 Linux 试过，不意味着其他发行版或 Windows 可直接加载。

手动构建时，在专供实验的 Setsuna 源码副本中添加 `crates/rime-probe/src/lib.rs`（复制 `setsuna_bridge.rs`），添加包名 `rime-probe`、版本 `0.1.0`、edition `2021`、`[lib] crate-type=["cdylib"]`，依赖 `setsuna-engine={path="../engine"}` 和 `setsuna-artifact={path="../artifact"}`。构建 `cargo build --offline --release -p rime-probe`（先用原版 `--locked` 构建拉取依赖）；Linux 下以 `cc -O2 -fPIC -shared` 将 `setsuna_lua.c` 与 `librime_probe.so` 及本机 librime-lua 所用同一 ABI 的 Lua 库链接，并设置能找到 Rust 库的 rpath。

将滤镜复制到独立的 Rime 测试目录 `lua/`，在生成的 `build/jaroomaji.schema.yaml` 的 `engine/filters` 首位添加 `lua_filter@*setsuna_filter`，并在顶层 `setsuna/library`、`setsuna/manifest` 指定本机绝对路径。这些是临时沙箱改动，不能直接改日用 build。然后运行 `ajimee.py --dataset` 和 `check_sentences.py`。

Cymbidium 接入原型的公开压力集首选 84/100、前六 92/100，5,299 键 P95 约 11 ms。既有 42 个短句、56 个单独活用及 6 个简码／同音词案例通过；同一镜像缺少模块时，五条探针的全部候选和未装滤镜时一致。公开压力集是开发对照，不是独立 200/60 发布验收。加入 15 ms 等待预算后重跑：首选 84/100、前六 92/100、5,299 键 P95 为 11.56 ms，既有回归全部通过。线程测试覆盖超时、忙时跳过、拒绝迟到结果和句柄释放。对 AJIMEE 同一批有左文的 100 条，独立引擎去标点对照中，Cymbidium 不读／读取数据集提供的前文，首选为 71／81、推理 P95 为 13.18／15.75 ms；Diphylleia 为 69／74、47.96／54.49 ms。前文效果值得在 Rime 验证，但这些数据集前文不等同于已经上屏的文字，也不是发布验收。另用 AJIMEE 有左文的分组中去标点后至少 14 假名的条目压力测试，但**未向引擎提供左文**：可回放 69 条、另跳过 1 条未支持转写；首选 46/69、前六 57/69、4,332 键 P95 为 13.12 ms。这一分组不算发布验收；隔离原型可设置 `setsuna/committed_context: "true"`，只将同一 Rime 会话中最近一次实际日语提交的末尾至多 96 字节供给本地引擎；默认关闭，不读取应用周围文本、不写入文件。用 `check_setsuna_context.py REPLAY SHARED SANDBOX_WITHOUT_CONTEXT SANDBOX_WITH_CONTEXT` 验证：提交「写真を撮る」后，`toruyounishimasu` 首选由「取るようにします」变为「撮るようにします」。上下文变更清除候选缓存。现有 104 项回归在上下文开启的沙箱通过；各用例不提交文字，不能当作连续写作验收。独立 200/60 验收和 Windows 桥接仍未完成。
