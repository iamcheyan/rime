# 水杉输入法与 Nova v1：中文候选重排对照

这是公开文档与源码的对照笔记，不是同机跑分，也不是替换 Nova 的决定。本文所说的 Nova 接入以双拼整合分支 `0f45530` 为观察快照，不把该实现等同于所有已部署版本或全拼方案。

## 模型、训练与运行方式

| | 水杉 `model-v1` [1–3] | Nova v1 [5–6] |
|---|---|---|
| 架构 | 两款字级 Transformer：6 层、宽度 192、4 头；8 层、宽度 448、8 头 | 12 层中文 GPT‑2，宽度 768、12 头；底座约 1.02 亿参数，不含附加头 |
| 权重 | 425 万 / 2486 万参数；int8 Safetensors，4.5 / 25.5 MB | Q8_0 GGUF，约 116 MB |
| 训练 | 中文 C4 与 LCCC；各约 11,500 / 11,000 步 | 从 UER 中文 GPT‑2 继续训练约 22 亿字、13.6 万步；包含逐字预测及同码比较损失。上游还提供人名地名及分词辅助头，不应据此推断我们的 Rime 桥接调用了这些头 |
| 候选来自哪里 | 引擎切音节、查词、沿词网格组句；模型不生成候选 | Rime 查声笔码表，长输入可额外搜索有限组句；Nova 对送入的文字评分，不自由生成文字 |
| 何时改首选 | 保护可信的整段词典命中；独立 Rime 插件要求首选是组句、至少两个候选覆盖当前分段。官网所述 Rust 引擎接入则把模型选中的整句放在引擎原首选之后，不能当作空格首选 | 双拼整合实现可以比较符合条件的同码词和整句。有前文时最多送 4 个候选；挑战者平均每字对数概率至少领先 0.35 才提升为首选 |
| 怎么用上文 | 支持传入已上屏文本；较新的逐键版本会在上屏时编码前文，后续复用已算过的候选前缀 | 保留最近约 12 个汉字，模型以前文为条件，仅累计候选部分的分数；不写回词频、不在线更新权重 |

水杉另有 **`rerank-v1`**：8.2 MB（约 8M）和 30.8 MB（约 25M），采用 ONNX Runtime 的 ORT 格式和逐键续算。不要把这一代的结果套到网页介绍的 4.5 MB 或 25.5 MB 权重上。[2]

## 公开结果该怎么读

- 官网 60 条手写句的逐键评测中，有 56 条属于引擎组句。该组首选命中：引擎原序 **41/56**，快速模型 **49/56**（改对 10、改错 2），高精度模型 **52/56**（改对 11、改错 0）。正确答案原本就在候选池中的有 52 条；只在这 52 条里挑选是另一种口径，不等于端到端命中。[1]
- 上游扩大到 6317 条上下文用例后报告：旧 `model-v1` 的两款模型在整句任务上没有从加入上文中获益。不能由此推断较新的 `rerank-v1` 也无收益；也不能把接口支持上下文等同于模型会有效利用上下文。[2]
- 官网延迟来自 Apple M4 Pro，我们之前的 Nova 实验来自 Debian。单次打分、逐键 P95 和空格提交延迟也不是同一指标；本笔记没有在我们的候选池或输入链上跑过水杉权重，因此不做速度或准确率排名。[1–2]

## 回头重点看什么

1. **全拼连打**：先固定同一批候选和可接受答案，比较 Rime 原序、Nova、水杉逐键模型能从同一个池里选回几句、改坏几句。再独立回放真实按键与即时空格，分开报告候选覆盖、首位命中和实际提交。
2. **双拼短词**：先确认「她毕业后开始自己的」或「登上山顶可以开阔」，再打同一码 `siye`，分别观察「事业」「视野」。把有、无前文分开对照，并记录目标是否进池、门控是否放行。水杉现成插件保护词典首选，这类短词不宜照搬整句策略。
3. **手感与兼容**：在同一机器上记录逐键 P95、每句最慢键、空格 P95、超过 20 ms 的比例及内存；分开冷启动和热缓存。借鉴可信首选保护与跨按键续算，先不换默认模型。水杉现成 Rime 插件要求 librime 1.17.0+，还需多条组句候选（默认 `max_sentences: 1` 通常不够），不是直接替换 GGUF。[4]

## 来源

1. [水杉模型介绍及官网评测](https://msime.app/model/)
2. [chinese-ime-lm 仓库：新旧模型和扩大评测](https://github.com/metasequoiaime/chinese-ime-lm) · [测量记录](https://github.com/metasequoiaime/chinese-ime-lm/blob/main/docs/measurements.md) · [rerank-v1](https://github.com/metasequoiaime/chinese-ime-lm/releases/tag/rerank-v1)
3. [4M 模型卡](https://huggingface.co/metasequoiaime/pinyin-ime-reranker-4M) · [25M 模型卡](https://huggingface.co/metasequoiaime/pinyin-ime-reranker-25M)
4. [水杉的 librime 插件与门控说明](https://github.com/metasequoiaime/chinese-ime-lm/tree/main/integrations/rime)
5. [Nova 上游训练说明](https://github.com/nova-ime/nova-model) · [Nova v1 权重](https://github.com/nova-ime/nova-model/releases/tag/v1)
6. [本仓库 Nova 使用说明](sbzr_model_guide.md)；整合快照 `0f45530` 的 `lua/sbzr_nova_rank.lua` 和 `experiments/nova-lm/lua_bridge.cc`。
