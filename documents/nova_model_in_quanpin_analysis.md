# 全拼方案接入 Nova 本地语言模型（GPT-2）的可行性与架构分析

## 1. 现状结论

**在当前架构下，全拼方案（`sbzr_pinyin`）完全没有 Nova GPT-2 模型的参与。**
全拼模式下的所有候选词排序与整句输出，均由 Rime 原生引擎的 `script_translator`（词库静态权重、单字频度及本地 `userdb` 历史记录）独立决定。

---

## 2. 为什么当前全拼无法直接使用 Nova 模型？

当前项目中的 Nova 接入层（[lua/sbzr_nova_rank.lua](file:///Users/tetsuya/chezmoi/dot_local/share/rime/lua/sbzr_nova_rank.lua) 与 [lua/sbzr_nova_sentence.lua](file:///Users/tetsuya/chezmoi/dot_local/share/rime/lua/sbzr_nova_sentence.lua)）是**深度绑定“声笔自然双拼”**的特性实现的。主要存在以下三层阻碍：

### 2.1 配置层阻碍
- [sbzr_pinyin.schema.yaml](file:///Users/tetsuya/chezmoi/dot_local/share/rime/sbzr_pinyin.schema.yaml) 的过滤链（`filters`）中只有：
  ```yaml
  filters:
    - simplifier
    - lua_filter@en_switch_filter
    - uniquifier
  ```
- 方案中既没有配置 `lua_filter@*sbzr_nova_rank`，也没有定义控制模型开启的开关 `sbzr_nova_on`。

### 2.2 Lua 过滤门禁阻碍（偶数码假设）
在 [lua/sbzr_nova_rank.lua](file:///Users/tetsuya/chezmoi/dot_local/share/rime/lua/sbzr_nova_rank.lua#L127) 的过滤逻辑入口处，存在如下硬编码条件：
```lua
if not env.nova or not env.engine.context:get_option('sbzr_nova_on') or #code < 4 or #code % 2 ~= 0 or not code:match('^[a-z]+$') then
  for c in input:iter() do yield(c) end
  return
end
```
- **关键限制**：`#code % 2 ~= 0`
- **机理**：声笔自然双拼中，每个汉字严格由 **2 个字母**（声母+韵母）表示，因此有效拼音的长度必定为偶数（2, 4, 6, 8...）。
- **影响**：全拼的编码长度是完全可变的（例如 `cheyan` 为 6 键、`nihao` 为 5 键、`zhongguo` 为 8 键）。一旦用户输入奇数键（如 `nihao`），即便挂载了过滤器，也会在第 127 行直接被抛弃跳过。

### 2.3 底层长句解码器步长阻碍
在组句模块 [lua/sbzr_nova_sentence.lua](file:///Users/tetsuya/chezmoi/dot_local/share/rime/lua/sbzr_nova_sentence.lua#L3) 中：
```lua
local widths = {2, 4, 6, 8}
```
- 该解码器通过 2/4/6/8 的固定切片宽度在词典中检索单字、双字、三字、四字词进行 Beam Search 组句。
- 全拼由于每个音节的字母数从 1 到 6 不等，固定的 2 字符步长无法正确识别全拼的词语边界。

---

## 3. 全拼支持 Nova 的设计思路与改造方案

要让全拼模式同样享受到 Nova GPT-2 本地模型的上下文重排能力，建议将 **“候选词重排（Ranker）”** 与 **“长码组句器（Sentence Decoder）”** 彻底解耦。

### 3.1 核心洞察：语言模型评分与按键编码无关
语言模型的核心能力是计算条件概率：
$$P(\text{候选词} \mid \text{已确认前文上下文})$$
- 模型的输入仅为**纯汉字文本**（如 `前文="今天晚上吃"`，候选词=`["火锅", "烤肉", "活着"]`）。
- 模型**完全不关心**这些汉字是通过全拼（`huoguo`）还是双拼（`hkgk`）输入的。

### 3.2 分阶段落地路线

#### 阶段一：全拼候选词上下文重排（高性价比，推荐首选）
在不引入全拼复杂组句的前提下，直接为全拼挂载轻量级重排器：
1. **重构过滤入口**：
   - 提取通用的 `nova_rank_base.lua`，对于全拼方案，移除 `#code % 2 ~= 0` 的硬性约束。
2. **复用上下文缓存**：
   - 继续沿用已有的 `M.current_history` 记录机制（记录前文 ~12 个汉字）。
3. **针对 Rime `script_translator` 输出打分**：
   - 获取全拼引擎匹配出的前 $N$ 个（例如前 4 个）覆盖整段输入的候选词；
   - 调用 C 语言底层扩展 `env.nova.score_context(texts, current_history)`；
   - 当最高分候选的对数概率优势超过设定阈值时，将其提升为首选。

#### 阶段二：全拼动态组句（可选进阶）
若全拼也需要像双拼那样进行多片段路径拼接：
- **方案 A（利用 Rime 分词）**：通过 `context.composition:toSegmentation()` 获取 Rime 引擎自身的拼音分词切片（例如 `che'yan` 切分为 `che` 和 `yan`），再沿分词节点进行网格搜索。
- **方案 B（利用现有全拼索引）**：直接依赖 `script_translator` 自带的整句切分结果，仅由 Nova 对不同整句候选进行终审排序。

---

## 4. 性能与延迟考量（macOS）

1. **全拼歧义度高于双拼**：
   - 全拼可能存在多种切分歧义（如 `xian` -> `先` vs `西·安`）。
   - 为避免模型评分拖慢击键，必须对送入 Nova 评分的候选数量施加硬上限（建议 `max_candidates <= 4`）。
2. **延迟指标锁定**：
   - 在 macOS M 系列芯片上，调用 `sbzr_nova_native.so` 评估 4 个候选词的平均耗时约为 2~5ms，完全不会引起肉眼可见的按键卡顿。
