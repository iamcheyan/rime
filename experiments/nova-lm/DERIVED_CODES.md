# 自动三码派生与中文连打（未部署）

同一词库、Gram每码8项、完整组句及现有补词表，无用户学习，逐键输入完立刻空格。两类独立对照：

1. 限制自动词表中四码以下却输出超过4字／6字的词，保留shortcut、userdb和zdy；分别过滤64／5行，新200口语＋26文章实际提交仍为77／4，没有改善，不采用。
2. 去掉 `derive/^([a-z]{3})[a-z]$/$1/` 的自动4→3码派生，重新构建沙箱prism，不删除词库中明确的三码编码。不能只改build里的algebra，否则旧prism仍生效。

| 即时空格精确命中 | 原自动派生 | 关闭自动派生（无Nova） | 关闭自动派生＋限时Nova |
|---|---:|---:|---:|
| 新200口语 | 77 | 91 | 93 |
| 新26文章 | 4 | 6 | 6 |
| 旧200口语 | 76 | 88 | 89 |
| 旧60文章 | 10 | 14 | 14 |
| 旧180自编句 | 119 | 129 | 130 |

旧440条对照关闭派生后分别改对12、4、10条，零正确首选退步。即使无模型，首选改善也跨样本出现。无Nova旧集合逐键P95 3.05ms；限时Nova旧集合18.03ms、新集合19.39ms。仍很低的首选绝对值说明这不是发布成品。

复现：`filter_short_long.py SANDBOX --disable-derived3`，在外部沙箱编译 `sbzr.schema.yaml` 重建prism，恢复相同已测的grammar和blind_probe配置，关闭学习后用 `check_space_commit.py` 比较。所有输入按键固定，不改编码、不写入答案。

风险：习惯自动三码补出四码词的用户会少一些补全候选（明确三码不变）；不能默默部署替换用户打法。现用 `sbzr`、日语与原prism未修改。后续应把自动三码作为手动补全通道而非整句切分词边，或评估独立精确码方案；需测明确三码、四码快捷词和中日切换。

## 手动三码通道原型（未部署）

`sbzr_three_code.lua` 只在整段输入恰好3个小写字母、segment.start=0时代理原生 `table_translator`；不是给精确主翻译器增加词边。先保留原含派生规则的prism，另名 `sbzr_derived.prism.bin`；主schema删除自动派生并编译主prism。在沙箱添加 `lua_translator@*sbzr_three_code`，配置 `three_code/dictionary: sbzr`、`three_code/prism: sbzr_derived`、`enable_user_dict: false`、`enable_sentence: false`、`enable_completion: false`、`initial_quality: 1000`。不在日用build中手改。

试过手写候选重建，但它破坏原质量和排序，已不用。现版直接保留原生Candidate对象、质量及顺序。固定从常用二字词表采样150个三码：旧首选150/150保留，旧首屏所有项150/150仍在新前30里；完整30候选列表只有104/150逐项一致，不能宣称完全相同。226条即时空格（200新口语、26新文章）与精确码方案的提交文字逐项一致，仍91/200与6/26，逐键P95 3.14ms。`srfa`与日语往返通过。短码覆盖有希望保住，但尾部排序差异和Windows实机仍需复测；未部署。

## 单路原生翻译器路由（未部署）

`sbzr_exact_router.lua` 在完整输入正好三码时只调用旧派生prism的原生翻译器，其他输入只调用精确prism的原生翻译器，避免双通道混排。用 `lua_translator@*sbzr_exact_router` 替换主 `table_translator`，不要再并行挂 `sbzr_three_code`。three_code 档除旧prism外，sentence、initial_quality、max_homographs等需与原翻译器相同。只在隔离已编译schema测试，尚未提供跨平台安装器或同步用户学习桥接。

150组三码完整前30候选逐项与原版一致（原并行通道只有104组一致）；226条即时空格的文字与精确主翻译器一致，仍91/200、6/26，逐键P95 2.61ms。再加限时Nova，本轮98/200、6/26，P95 19.06ms；150组三码仍逐项相同。但用户四条回归只首选2/4、首屏4/4，限时调度仍会影响结果，所以不部署。具体不能用98条这一轮数字宣称稳定准确率。
