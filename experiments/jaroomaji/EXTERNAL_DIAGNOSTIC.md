# 外部诊断回放 v1

`sample_external.py` 固定数据哈希及抽样办法，从 [Tatoeba](https://downloads.tatoeba.org/exports/per_language/jpn/jpn_sentences.tsv.bz2) 抽 200 条日语短句，用 SudachiPy 0.6.10 和 SudachiDict-core 20260428 推算读音；从 AJIMEE JWTD_v2/v1 有左文的部分选可转写的 69 条较长片段，回放时不提供原左文。第三方原文、样本与模型均不入仓。Tatoeba 自动读音、体裁及单一参考写法未经人工复核；AJIMEE 长片段已经用于开发诊断，且缺了原前文。**均不作为最终盲测验收。**

用 `sample_external.py TATOEBA_BZ2 AJIMEE_JSON OUTPUT_DIR` 生成，随后运行 `ajimee.py` 的 `--release DAILY_TSV LONG_TSV` 测量并验证未达标时返回退出码 2。此处使用关闭左文的 Cymbidium Rime 原型：短句 141/200 首选、逐键 P95 5.58 ms；长片段 46/69 首选、P95 13.10 ms；共 11,407 键，P95 9.15 ms。首次日用验收仍须用独立、复核读音与可接受写法的数据，并保留真实上屏顺序评价上下文。

## 错例分流

在 `ajimee.py` 加 `--include-candidates` 保留完整候选（仅供本地分析），用同版本 Sudachi 环境运行 `audit_variants.py REPORT.json OUTPUT.json`。该脚本要求词元的规范写法、读音和词性全部相同，才把首选标为「可能的表记变体」，不修改验收分数或答案。

| 组别 | 首选完全一致 | 首选疑似写法差异 | 正解精确匹配但排在后面 | 前 30 无精确匹配 |
|---|---:|---:|---:|---:|
| 短句 | 141 | 28 | 15 | 16 |
| 长段 | 46 | 2 | 11 | 10 |

隔离调试中抓取 269 条完整输入的罗马字投影，全部还原到各自样本给出的假名。这不验证自动读音本身，但排除这批全长输入在 Rime 投影时发生变形。疑似写法差异仍要人工复核，不能直接记为正确；长段的真实错读／同音歧义更突出。增长搜索宽度并未提高公开集首选（参见 SETSUNA.md），因此不把单纯加宽搜索作为下一步主方案。

样本 SHA-256：`daily.tsv` 为 `bf49df9503d288738fa7bc6a8eb7c1d672bc1656bd266503d0fa783ce4460e1b`；`long.tsv` 为 `418685e348d78f1393943c0f2bf72b4354789254732dcc199b56c164824c7322`。
