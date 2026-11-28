# 外部诊断回放 v1

`sample_external.py` 固定数据哈希及抽样办法，从 [Tatoeba](https://downloads.tatoeba.org/exports/per_language/jpn/jpn_sentences.tsv.bz2) 抽 200 条日语短句，用 SudachiPy 0.6.10 和 SudachiDict-core 20260428 推算读音；从 AJIMEE JWTD_v2/v1 有左文的部分选可转写的 69 条较长片段，回放时不提供原左文。第三方原文、样本与模型均不入仓。Tatoeba 自动读音、体裁及单一参考写法未经人工复核；AJIMEE 长片段已经用于开发诊断，且缺了原前文。**均不作为最终盲测验收。**

用 `sample_external.py TATOEBA_BZ2 AJIMEE_JSON OUTPUT_DIR` 生成，随后运行 `ajimee.py` 的 `--release DAILY_TSV LONG_TSV` 测量并验证未达标时返回退出码 2。此处使用关闭左文的 Cymbidium Rime 原型：短句 141/200 首选、逐键 P95 5.58 ms；长片段 46/69 首选、P95 13.10 ms；共 11,407 键，P95 9.15 ms。首次日用验收仍须用独立、复核读音与可接受写法的数据，并保留真实上屏顺序评价上下文。

样本 SHA-256：`daily.tsv` 为 `bf49df9503d288738fa7bc6a8eb7c1d672bc1656bd266503d0fa783ce4460e1b`；`long.tsv` 为 `418685e348d78f1393943c0f2bf72b4354789254732dcc199b56c164824c7322`。
