# 中文词库清理：低频与可疑词条的审阅规则

本轮按“常用词优先、冷词保留但不争首选、明确错误词条才删除”处理。词条是否能在公开语料中查到，只是审阅证据之一；不能因为某词在某一份语料缺席就自动删除。用户词库、快捷词、个人动态词频和真实输入日志均不参与审计。

## 证据层级

1. **词义与用例**：权威辞书、可靠古籍/现代语料的实际用例。先区分固定词、专名、历史用语和偶然的连续字片段。
2. **独立频率参考**：SUBTLEX-CH 字幕词频、CppJieba 主词典词频可提供不同语域的支持信号。二者单位与语料不同，不直接换算成 Rime 权重，也不以单一来源覆盖现有排序。
3. **词库来源与实际入口**：记录条目来自哪些表，确认该表是否被当前方案导入。未启用的原始大词表不能单独构成运行时污染证据。
4. **决定**：确认错误/错误切分的固定词条才从活动词库视图删除；真实但冷门的词留在词库，并通过现有低权重或专用层避免挤占常用词首选。证据不足则只列入审阅样本。

## 本轮例词

| 词条 | 证据与判断 | 处理 |
|---|---|---|
| `个中趣` | 不是乱码。辞书与古典诗文记录了“个中趣”这一书面表达，含“其中的意趣”义；属于低频古典用语，不适合作常用首选，但仍有检索价值。 | 保留编码：声笔 `gzqu`、双拼 `gezsqu`、全拼 `ge zhong qu`，把权重从 2000 封顶降到 1000。 |
| `改战区` | 可在新闻句子“军区改战区”中作为连续字片段出现，但没有证据表明它是独立固定词条。当前词条是导入词库产生的片段，且被用户指出为不自然候选。 | 从活动 `base`、`sbzr.full`、`sbzr_pinyin` 视图移除；不修改未启用的上游原始词表。 |
| `与战斗` | 公开词典以“与……战斗”作为“开战”的释义模板，符合解释文本切片而非独立固定词条的特征。 | 从活动 `base`、`sbzr.full`、`sbzr_pinyin` 视图移除。 |

“改战区”是一个有限个案，不据此推断所有低频三字串都应删除。类似条目先审来源、上下文和固定词义，再逐项进入 reviewed manifest。

## 反例：频率参考缺席不代表词条错误

固定随机抽查低可信候选时发现，未命中两份外部频率表的词仍可能是合法词：

| 词条 | 查证 | 结论 |
|---|---|---|
| `返甬码` | 宁波日报报道该名称用于当地返甬人员行程报备。 | 地域性、时效性专名；不能因通用语料不收录而删。 |
| `砂浅儿` | 辞书释为“比较浅的沙锅”，属于器物名词。 | 真实但低频的词；保留检索能力。 |

这两例说明 SUBTLEX-CH 与 CppJieba 只能给出通用语域的旁证。复核可用：

- [宁波日报：“返甬码”报道](https://daily.cnnb.com.cn/nbrb/html/2022-08/26/content_1331877.htm?div=-1)
- [“砂浅儿”词条](https://www.chineseboost.com/cidian/%E7%A0%82%E6%B5%85%E5%84%BF/)

## 公开参考与限制

- [SUBTLEX-CH 项目页](https://www.ugent.be/pp/experimentele-psychologie/en/research/documents/subtlexch)介绍基于电影字幕的中文词/字频率；字幕语域不等于所有输入场景。
- [SUBTLEX-CH 论文](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0010729)及其补充数据说明 `WCount` 等字段。频率只用于佐证，不作为自动删除规则。
- [CppJieba 词典](https://github.com/yanyiwu/cppjieba/blob/master/dict/jieba.dict.utf8)是分词词典，适合作为另一种词汇/词频参考，不等同于键盘输入行为。
- [`analysis/wordfreq-external/`](../analysis/wordfreq-external/)保存此前固定版本的来源、hash、许可审查和交叉对照；它记录的是 2026-08-28 的快照，不代表当前上游最新数据。
- 辞书与用例参考：[“个中趣”辞条](https://www.guoxuedashi.com/chengyu/60329t.html)、[古典诗词用例](https://www.shidianguji.com/mingju/7675346392143364122)。这些来源足以说明它不是乱码，但不能证明其现代口语高频。
- “改战区”的检索结果主要是“军区改战区”等新闻句中的片段；这种检索不能证明它是稳定词条，故只支持将其从常用候选词条中移除。
- “与战斗”所见的释义模板可在[“开战”词条](https://www.chaziku.com/cidian/kaizhan/)核对；具体证据是释义中“与……战斗”，不是“与战斗”作为独立词语。

## 可复核操作

```sh
python3 scripts/audit_lexicon_candidates.py --limit 100 --seed 2471
python3 scripts/lexicon_cleanup.py --dry-run
```

候选审计脚本读取 `sbzr.dict.yaml` 当前导入的活动词表（包括根目录 `sbzr_common34`、`sbzr_extra`）和已提交的外部对照表，最多打印 100 行固定随机样本；未被 Rime 或扩展默认表加载的 `sbzr.extended.common` 不进入审计。结果是人工审阅队列，不执行写入。清理脚本只处理 `analysis/lexicon-cleanup-reviewed.tsv` 的明确删除项和 `analysis/lexicon-cleanup-demotions.tsv` 的明确降权项，且只改活动生成视图 `base`、`sbzr.full`、`sbzr_pinyin`；不改未启用的扩展词表或个人数据。
