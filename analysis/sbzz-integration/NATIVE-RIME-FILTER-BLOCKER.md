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
