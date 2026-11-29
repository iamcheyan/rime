# SBXLm「声笔自整」参考资料

这是一份只供阅读和对照的上游源码快照，**不是可直接部署的 Rime 配置**，也没有改动本机日用输入方案。

## 来源与文件

- 上游：[`sbsrf/sbsrf`](https://github.com/sbsrf/sbsrf)
- 固定版本：[`1fc45eb39f6064407325d2bcf22cd745791a4505`](https://github.com/sbsrf/sbsrf/commit/1fc45eb39f6064407325d2bcf22cd745791a4505)
- `source/` 保留上游 `sbxlm/` 目录下的原相对路径，包含 `sbzz`、`sbhz`、`sbpy`、上游 `sbzr` Schema、共用 YAML、默认方案列表和 20 个 Lua 源文件。
- [SOURCE.json](SOURCE.json) 记录每个拷贝文件的字节数、SHA-256 与上游 Git blob，以及未复制的词典依赖。

运行 Schema 还需要 `sbpy.base`、`sbpy.ext`、`sbpy.tencent` 等词典，合计约 52.6 MB；本参考包没有复制这些词典，也没有复制整个声笔仓库。

## 声笔自整的结构

`source/sbzz.schema.yaml` 定义了方案名「声笔自整」，并从 `sbpy.schema.yaml` 继承主要的输入引擎、词典与 Lua 处理器。它有四种模式：`free`、`fixed`、`popping`、`mixed`；开关 `reset: 2` 默认选中第三项 `popping`（顶功）。

`sbzz` 的编码转换与本地 `sbzr` 不同：它在声笔拼音基础上应用自然码双拼转换，再把数字 `1–5` 映射为五种笔画码（`e/i/u/o/a`），并派生二码、三码简码。它使用 `sbpy` 词典包，且将 `translator/fix_combination` 设为 `true`。

## 自动顶屏怎样工作

`sbzz.schema.yaml` 把 `sbxlm.yaml:/zzhz_popping` 接到 `speller/popping`。Lua 顶屏处理器 `lua/sbxlm/popping.lua` 在 `speller` 前运行，只处理 `abc` 或标点段，并按当前模式、输入形状、下一按键和当前候选菜单决定动作。

主要规则包括：

1. 当前编码由一个或多个声母起始的音节形态组成并以元音结尾时，下一键若是声母，处理器尝试确认当前候选并提交；成功后再把这个新声母交给 speller，作为下一段输入的开头。这就是连续输入时按边界自动顶屏的核心。
2. 另一条规则以分号为触发键，使用 `prefix: 0` 和 `strategy: ignore` 处理末尾声母边界。只有模式和编码正则匹配时才走这条路径。
3. 顶屏要求前段确实有候选；没有候选时规则会失败并继续普通按键处理。因此这不是无条件按键数上屏。

`source/sbxlm.yaml` 中的 `zzhz_bindings` 另外为数字、Tab、分号和撇号配置了候选／码段操作序列；它们和顶屏规则分开，不能把这些按键绑定等同于 AEUIO 选字。

## 选字键与 AEUIO

`sbxlm.yaml` 的通用预设默认列出 `_aeuio`，但 `sbpy.schema.yaml` 覆盖为 `alternative_select_keys: "_23789"`。`sbzz` 继承 `sbpy`，因此自整方案的默认替代选字配置是数字键这一组，不是 AEUIO。

AEUIO 在这里不是顶屏功能，也不是自整的必要条件。自整顶屏主要由后续声母触发；输入规则中的数字还参与笔画编码。

## 与声笔鹤整、声笔自然的区别

- `sbhz.schema.yaml` 同样接入 `zzhz_popping` 与 `zzhz_bindings`，但它的拼音转换表按小鹤双拼映射；`sbzz` 使用自然码映射。两者共享自整／鹤整的顶屏规则。
- 上游 `sbzr.schema.yaml` 走另一套声笔自然词码：`speller/popping` 接入 `zrxh_popping`，没有接入 `zzhz_popping`；其模式、词典与顶屏边界都不应和 `sbzz` 混为一谈。
- 本机 `iamcheyan/rime` 的 `sbzr` 又有本地扩展，包括无限码长整句、Easy English 和 Nova/GPT‑2 处理器；AEUIO 实验分支则是手动启用一次后用元音选候选。这两者都不是上游 `sbzz` 的自整实现。

## 对移植到本机 sbzr 的判断

架构上可以借鉴「先验证前段候选，再由下一段起始键触发提交」的处理器路径，但不能把 `zzhz_popping` 的输入正则原样复制过来：它匹配的是 `sbpy` / `sbzz` 编码形态。本机 `sbzr` 使用另一套编码和整句候选路径。

移植前需要用本机 `sbzr` 的真实编码重建边界条件，并区分中文候选与 Easy English；还要验证短码、候选缺失、连续句子和日语切换。自动提交会提前固定前段候选，后续整句排序（包括 GPT‑2）就不能再改变已提交部分。应把它作为可独立开关的输入模式评估，而不是默认替换当前整句流程。

截至本资料整理时，这些结论来自源码静态追踪；**没有在沙盒中实际运行 `sbzz` 按键回放**。本目录未改本机 Schema、未部署、未触碰 `main`。
