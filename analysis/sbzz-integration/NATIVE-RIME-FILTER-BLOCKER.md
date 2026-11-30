# 原生 Nova Rime Filter 沙箱接入检查

**结论：原生插件和模型资源能编译、能被沙箱实例化并加载；不能安全接入当前 SBZZ 候选链。** 这次只在临时目录 `/dev/shm/sbzz-replay-xjvwjkyg` 实验，未安装系统插件、未部署、未改 `~/rime` 或默认 schema。

## 当前事实 / 接入契约

- 检查的上游源码为对话工作区缓存中的 `nova-macos` commit `821e6858eb069732f00b9feeb13645af56d3f300`，`nova-lm/nova_lm.cc`。系统当前有 Boost 1.83 开发包、librime/librime-dev 1.13.1、Lua 插件；上游缓存含 GGML `ac6f7b44f60fde0091f0b3d99afde48f8c99b13a`。
- 原生模块注册名为 `nova_lm`，`RIME_REGISTER_MODULE(nova_lm)` 注册 `nova_lm_filter`。上游 `nova.schema.yaml` 顺序为 `lua_filter@*nova_sentences` → `nova_lm_filter` → `uniquifier`。macOS 上游构建脚本将插件放在 `lib/rime-plugins/librime-nova-lm.dylib`；本次 Linux 沙箱为避免系统安装，通过回放进程 `LD_PRELOAD` 加载本地 `.so`，并在测试回放 traits 中显式启用 `nova_lm` 模块。
- `nova_lm` 配置字段：`enabled`、`debug`、`model`、`charmap`、`rare`、`tau`、`sentences`、`beam`、`threads`、`context`、`drop_orange_context`、`repick`、`repick_tau`、`reading_weight`、`entity`、`entity_threshold`。模型/字表默认路径分别是 `nova_lm/gpt2.gguf`、`nova_lm/charmap.tsv`；相对路径先查 Rime user data，再查 shared data。`rare` 默认 `nova_rare.txt`，lexicon 默认固定读取 `nova_lexicon.txt`（没有对应 `GetString` 配置项）。rare 文件首行格式 `rare_share<TAB>阈值`，后续为 `双拼码<TAB>字<TAB>读音占比`；lexicon 为 `#total<TAB>总数` 后接 `词<TAB>词频`。
- 资源来自缓存的 Nova 上游源码/发布资产，全部复制到临时 user data：模型 SHA256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`；charmap SHA256 `dd2acac0bbf15361653be94d6fe74736f38ed365702b1d7b799167b3366e77a6`；`nova_rare.txt`、`nova_lexicon.txt` 来自对应上游源码 `nova-schema/`。四项均未加入 Git。

## 实际测试

- 上游 `nova_lm.cc` 对系统 librime 1.13.1 + Boost 1.83 + 缓存 GGML 做了独立 C++17 syntax compile 和共享库 link，均通过；沙箱产物 SHA256 `dc8556872aa9504518c5af5c4d39c2c89d31631b32ebf7dec203331dbaadb0ce`。测试插件没有复制到系统 `rime-plugins`。
- 在新建隔离 Rime profile 的 SBZZ schema 中临时追加 `nova_lm_filter`，资源按上述路径接入，测试回放显式加载模块。原生 Filter 被实例化；debug 日志实证：`load ok .../nova_lm/gpt2.gguf 212ms`。候选/空格回放：`womf → 我们`（space commit 0.408 ms），`xnli → 心理`（space commit 25.282 ms）。输出与当前 SBZZ 基线相同；这只能证明插件与资源加载及过滤器链调用，**不能证明 Nova 对 SBZZ 候选做了评分/重排**。
- 真实阻塞：`NovaLmFilter::Apply()` 只有在 Context property `nova_tree` 长度大于 1 时才调用 `rewrite()`。此树由上游 `lua_filter@*nova_sentences` 生成，节点包含 Nova 的切分/双拼码语义。当前 `sbzz` schema 没有该 predecessor/property，SBZZ 的声笔编码也不是 Nova charmap 的两字双拼码。因此仅把 Filter 加到 SBZZ 链会成为模型已加载但候选直通的空接入；伪造 `nova_tree` 或把 SBZZ code 当作双拼码会给出无效验收，故停止，不改正式 schema。
- 按当前分支真实运行 `experiments/nova-lm/sbzz_accept.py`：四方案真实空格提交通过（SBZR/SBZZ `womf→我们`、easy_en `hello→hello`、jaroomaji `nihon→日本`）；同会话切换通过；现有 Lua Nova 实评分 6 批；SBZZ 文章回放两轮提交一致（off 命中 dev/holdout 10/36、2/18；on 15/36、4/18）；SBZR 上游/集成回归菜单及空格提交均 `270/270` 完全一致；快捷词和 user table 覆盖通过。Nova 开启延迟仍高（两轮逐键 P95 43.450/69.915 ms，196/204 键超过 20 ms），关闭时 P95 0.731/0.685 ms、无键超过 20 ms。
- 一个无效实验轮次使用了非默认 `build-native` 输出目录，回放仍读旧 `user/build`；另一个轮次未把 `nova_lm` 加入测试 traits 模块列表。这两轮没有作为通过证据；修正后在回放实际读取的 `user/build` 重建并显式启用模块，获得以上加载和回放证据。

## 下一步阻塞

要继续 native 路线，须先做一个兼容 SBZZ 的候选树生产器/打分适配层：定义 SBZZ 输入码到字的合法映射，构造 native filter 所需树和候选边界，并证明空格提交不改变非目标候选。上游 Filter 本身面向 Nova 全拼/双拼分块，不是可以直接替换 Lua ranker 的通用 Rime 候选排序器。当前保留 blocker，不把未验证的 Filter 接入正式 schema。

## Follow-up：候选表示与兼容性复核（2026-11-30）

### Git / 边界

- 开始时 `feature/sbzz-integration` 与 `origin/feature/sbzz-integration` 均在 `e72cab0540818a2efb92911f353a345cd74dc355`；该提交存在，工作区干净。所有运行时构建、诊断过滤器、回放器和模型日志均留在新的 `/dev/shm/sbzz-native-evidence-b6rlrxzi` 或脚本新建的 `/dev/shm/sbzz-replay-1xjk9k3c`。没有改 `~/rime`、日用 Rime 配置或部署。
- 上游 Nova 源码仍是缓存的 `nova-macos` `821e6858eb069732f00b9feeb13645af56d3f300`。运行的原生实验库 SHA-256 `dc8556872aa9504518c5af5c4d39c2c89d31631b32ebf7dec203331dbaadb0ce`；模型 SHA-256 仍为 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`。

### 源码与实测结构

- 上游 `nova_lm.cc` 的 `NovaLmFilter::Apply()` (约 526–567 行) 先取首候选和后续 `type == "sentence"` 的候选，再读取 Context 的 `nova_tree`；只有 `tree.size() > 1` 才调用 `rewrite()`。`rewrite()` (约 1136–1154 行) 要求每行至少 5 个 TAB 字段；字段 4 是按 Nova 音节切出的 key，`codes_of()` 只识别每字节两位小写码（或两位小写码后接大写辅助码 / `V`），并硬性要求 `codes.size() == text.size()`。随后 beam 按每个 key 的前两字节查 `Model::allowed`（约 769–781 行）。这是逐汉字、每字一个双拼码的语义，不是任意 Rime 候选排序接口。
- 上游 `nova_sentences.lua` (约 973–1019、1243–1300 行) 的 `build_tree()` 需要被解析为完整音节的输入、可对应的翻译器候选与解码跨度；序列化为每块一行 `flags\tbyte_start\tbyte_end\tkey\ttext[\x1fshare]\talt...`，并把首选必要时替换成 `type="sentence"` 的 Candidate。它不是只靠读取一个候选的 `text/preedit` 就能安全制造的树。
- 在隔离 Rime 回放中加了只透传的诊断 Lua filter，观测到 SBZZ 实际候选为 `type=table`、`start=0`、`_end=4`、`text=我们`、`preedit=womf`；同一菜单也有 `raw` 原码候选。基线与切换 `sbzz_nova_on` 后的列表均为 `我们`，实空格提交均为 `我们`。默认 sbzz schema 的过滤器链没有 `nova_sentences`，也没有设置 `nova_tree`。
- 在独立沙箱加载原生 Filter 与模型后，日志出现 `load ok .../gpt2.gguf`（约 214–258 ms）。日志中的首轮按键是异步加载期间的 `model not ready`；模型 ready 后没有 rewrite/score 行，和源码的 `nova_tree` 长度门槛一致。切换 `sbzz_nova_on` 得到 `@toggle\t1`，但该开关不是上游 native Filter 的配置/门控字段；候选列表和空格提交没有变化。此结果仅证明插件/模型可加载、开关可切换及候选链透传，**不证明模型参与了排序**。
- 对仓库 `sbzz.base.dict.yaml` 逐行统计：单字条目存在 code 长度 1/2/3/4/5 的变体（分别 26/3818/3676/3671/2 行）；多字候选也并非全都恰为 `2 * 汉字数` 个码键，例如二字/3键 281 行、三字/4键 151267 行。即使只取单字二键条目，375 个码对中有 767/3818 个「码对—字」组合不在 Nova `charmap.tsv` 的对应映射里：SBZZ `成 -> cg`，但 Nova `cg` 映射为「噌层曾蹭」而不含「成」；而 `我们 -> womf` 的 `wo/mf` 恰好能映射「我/们」。所以个别词表面编码碰巧对齐，不足以把 SBZZ 当作 Nova 双拼。直接把输入每两键切成一字会对 `cg` 产生错误字符集合；直接把完整词码塞进 block key 则违反 `codes.size() == text.size()`。SBZZ 上游词条还包含顶功/三码、前缀长度及不同字数与码长组合，不能无损转换成目前的树语义。

### 本轮回归

重新运行 `experiments/nova-lm/sbzz_accept.py`，新 sandbox `/dev/shm/sbzz-replay-1xjk9k3c`：四方案真实空格提交与同会话切换通过；Nova Lua 实际评分 6 批；SBZZ 文章 off/on 两轮空格结果可重复（off dev/holdout 10/36、2/18；on 15/36、4/18）；SBZR upstream/integrated 菜单及空格提交各 `270/270` 完全一致；快捷词与 user table 覆盖通过。此回归验证的是现有 Lua 路径，不是原生 Nova 重排。

### 建议的下一项可验证实验

不建议先伪造 `nova_tree`，也不建议把 SBZZ 码直接套进原有 `charmap.tsv`、`nova_rare.txt` 或 Nova 音节切分。最小而可判定的原生试验应在实验分支为 SBZZ 增加一个独立 candidate-adapter：收集覆盖完整输入、同为汉字且长度有效的真实候选；用现有 GPT-2 对候选原文做 `score(m, text)`（该函数在 `keys == nullptr` 时可只用语言模型分数）；只在一组明确定义的、非 protected 候选中排序，固定/用户选定/部分覆盖/异类型候选原序透传。记录每个候选原始 rank、模型分数、改后 rank、候选类型与真实空格提交；以 Nova 关闭组作对照，并要求至少一条可复现的候选重排明确来自不同模型分数。必须另外确认保护类候选和提交文本未变，再跑 `sbzz_accept.py` 与 SBZR 270 项回归。若此模型-only 排序的效用不够，再研究由 SBZZ 单字码表生成独立的 SBZZ charmap 与按真实候选边界构造树；届时必须明确处理 3/4 键单字及非 `2 * 字数` 词条，而不是声称与上游 Nova 的拼音码等价。

本轮在候选映射/树生成适配处仍判定 **blocked**；不接入正式 schema，不宣称原生评分或重排有效。
