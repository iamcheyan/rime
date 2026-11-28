# 同码表的原生语法模型对照（未部署）

比较原生 table_translator 和 script_translator，不修改编码或词表。使用 [万象语法模型](https://github.com/amzxyz/rime-wanxiang-data/releases/tag/LTS) 的 `wanxiang-lts-zh-hans.gram`（2026-11-18 资产，390786092 字节，SHA256 `e9ddd501b7d536bc5ea1346f8f900ae49a719a05be349e0a17cb27e717143ca5`），模型只放隔离测试目录，不入仓。下载地址为该 release 的同名文件。分发前另核实授权，不把原始模型随本仓库发布。

回放器默认未启用 octagram；本次增加环境变量 `RIME_REPLAY_OCTAGRAM=1` 显式加载。`RIME_REPLAY_KEY_TIMES=1` 输出每键时间，解析错误必须作为失败，不能当超快且全错的结果。语法配置 language=`wanxiang-lts-zh-hans`、collocation_max_length=6、collocation_min_length=2、collocation_penalty=-14、non_collocation_penalty=-6、weak_collocation_penalty=-100、rear_penalty=-18。模型放在沙箱用户根目录。

| 原生解码方案 | 200 口语首选 | 60 技术片段首选 | 另一篇60片段首选 | 全部逐键 P95 |
|---|---:|---:|---:|---:|
| 表格、无语法模型 | 49 | 4 | 2 | 0.223 ms |
| 表格、语法模型、每码1项 | 68 | 6 | 10 | 0.337 ms |
| 表格、语法模型、每码8项 | 76 | 10 | 10 | 1.519 ms |
| 拼音式 script、语法模型、每码8项 | 76 | 10 | 10 | 1.887 ms |

180 条自编聊天句在 table＋gram＋8项时首选118、首屏119，逐键P95 0.407 ms（原始基线首选82、首屏83）。这些样本多次用于开发，不是发布盲测。切换 script 并没有额外收益；真正有效的是启用上下文语法评分。还没达到验收线，不修改现用 schema。下一步对比 Gram 与 Nova 联合候选排序，验证中文快捷词和日语切换，无回退才发布。

## 联合 Nova（仍未部署）

在原表＋Gram（每码8项）的同一副本添加词频档组句、口语二／三字统计和至多两候选 Nova 评分，模型忙或等待超时保留原候选：

| Nova 等待 | 200口语 首选/首屏 | 旧60文章 首选/首屏 | 另一篇60文章 首选/首屏 | 逐键P95 |
|---|---:|---:|---:|---:|
| 关闭 | 76/135 | 10/17 | 10/15 | 4.03 ms |
| 12 ms | 81/135 | 10/17 | 10/15 | 16.16 ms |
| 16 ms | 85/135 | 10/17 | 10/15 | 19.88 ms |

180条旧自编日常句，关闭／16ms评分首选118／135，首屏均157；评分档逐键P95 14.46ms，17条改对、零首选退步。以上均是开发样本，模型是否在时限内返回会使成绩波动。

新增 `chinese_regressions.tsv` 与 `check_chinese_regressions.py` 强制验证用户实际输入，避免汇总指标掩盖严重退步。初版联合档仅1/4首选、3/4首屏，有粗俗长词侵入「我今天」。在同一模型档保留已添加的三四字补词表及用户示例常用前缀后，首选3/4、首屏4/4。`现在打字的效果非常的舒服` 仍排第二，未达到发布门槛，不替换现用配置。补词后的全部开发集指标待重跑，不能引用上表当作最终版本成绩。

运行 `RIME_REPLAY_OCTAGRAM=1 python3 check_chinese_regressions.py REPLAY SANDBOX SHARED`；任何一条首选不符返回2。
