# 声笔自然·Nova 实验版试用

方案 ID：`sbzr_nova`。保留声笔自然原码表，另加从 Nova 采用的万象 v18.1.8 基础词表转换的 500 个词，独立用户库。中文候选用官方 Nova v1 GPT-2 本地重排。模型不联网，不上传输入，不记录输入日志。

## 直接对比

进入本地文本框，输入编码，先别上屏，看候选。按 `Ctrl+Shift+F8` 开关 Nova；若应用占用了组合键，可按 F4 进 Rime 菜单切换「Nova GPT-2 v1 开 / 关」。切换后可清空重打。模型提到首选的候选标记为 `〔Nova GPT-2 v1〕`。换权重时，在 `sbzr_nova.custom.yaml` 的 `patch:` 中把 `"switches/@0/states"` 设为 `[新模型名 关, 新模型名 开]`，再重新部署：候选标记会从「开」状态取同一个名字，无须改 Lua。GGUF 文件名不一定是实际模型名，因此手工更换权重时请同时更新这项。

| 编码 | 本机干净用户库模型关 | 模型开 |
|---|---|---|
| jbds | 绝不等式 | 基本都是 |
| rgns | 如果你说 | 如果你是 |
| mgrd | 每个人的 | 每个人都 |
| sywm | 属于我们 | 所以我们 |
| hdrd | 活动热度 | 很多人都 |

这些都是实际新增词中的同码对比，不是把假词塞进日用词表。两种表达都合理时，模型选的不一定符合你的意图。你的个人词频会使结果变化。

## 日语与回退

- `Ctrl+.`：日语 `jaroomaji`。
- `Ctrl+,` 或在 `F4` 菜单选择「声笔自然」：切回中文方案。若不想使用 Nova 重排，按 `Ctrl+Shift+F8` 关闭。
- 原有中日英混输方案保留，没有给日语接中文模型。

## 测试日常手感

用你平常的编码输入三五句聊天或开发相关的文字。不需要专门适应新打法。留意：词有没有、翻页是否减少、是否乱改熟悉的首选、按键有没有明显拖顿。偶数码、至少 8 键的连打可尝试多路径组句；模型只重排查码后拼出的候选，不会自由补字。

## 实现边界

短模式最多比较 12 条覆盖整个输入的 4–32 字纯汉字候选；长模式按已有码表搜索完整切分，为不同切分保留位置，覆盖同一串编码即可参与比较，不再要求字数和原首选相同。8–16 键最多比较 12 条，超过 16 键最多比较 4 条，控制延迟。每字平均对数概率优势至少 0.35 才换首选。保留快捷词首选与原候选；`Ctrl+Shift+F8` 同时关闭扩展组句和模型。英文、日语和少于四码的输入绕过；组件缺失时回退原排序。未实现 Nova 原版的双拼解码树和跨上屏上下文。

### 长句回归

- `siyszegedachju` → 「使用这个打长句」进入首屏；本次回放排第二，第一是「使用这个大长句」。没有添加整句词条。
- `wozlxbls` → 我在下班路上；`wozlxblswdhfni` → 我在下班路上晚点回复你。这两条主要靠实验词典新增的两个常用短语，关模型也有效。
- `rgnsdycivjzdkeyicjkksomy` → 如果你是第一次安装可以参考说明，关模型则首选「如果你说第一次安装可以参考说明」。
- 与上一个版本相比：原有 12 条样本的首选正确数从 5 条降到 4 条（安装说明句回退）；另 8 条样本从 6 条增到 7 条。两批合计不变。本次样本最慢单键约 103 ms，不代表一般延迟；如感觉卡手，可先关 Nova。

## 换机安装模型

先把本分支配置放到输入法的 Rime 用户目录，再运行 `./rebuild`（Windows 用 Git Bash）。macOS/Linux 会在原有重建流程前准备模型，失败时仍继续重建 Rime；如不想安装模型，可运行 `RIME_SKIP_NOVA=1 ./rebuild`。Windows 由安装脚本调用小狼毫重新部署。

也可以单独运行模型安装脚本：

- macOS（Fcitx5 或 Squirrel）：`python3 scripts/install-nova-model.py`。需要 Git、CMake 和 Xcode Command Line Tools。两个前端同时存在时可用 `--frontend squirrel` 或 `--frontend fcitx5` 指定。
- Windows（小狼毫、Lua 5.4）：`py -3 scripts/install-nova-model.py`。需要 Git、CMake、Visual Studio C++ Build Tools；ARM64 原生版还需 ClangCL。脚本按小狼毫 `rime.dll` 的架构编译，而不是按 Windows 的系统架构猜测。
- Linux（Fcitx5）：`python3 scripts/install-nova-model.py`。需要 Git、CMake、C/C++ 编译器、`rime_deployer` 和带 Lua 的 librime；IBus 用 `--frontend ibus`。自定义共享数据路径用 `--shared-data-dir`。

三端共用同一份 Nova v1 `gpt2.gguf`（116 MB，校验 SHA‑256），只有原生评分库按平台编译。脚本把权重、评分库和本机加载配置写进 Rime 用户目录的 `sbzr-nova-local/`（不进 Git），不改现有 YAML 和用户词库。已有手工指定的 `sbzr_nova/library` / `sbzr_nova/model` 优先。可用 `--rime-dir` 指定非默认目录，用 `--no-reload` 只安装不重载。Linux 若已打开的会话还未重新加载，在 Rime 菜单点「重新部署」。

换机后运行一次 `./rebuild` 或安装脚本。Git 本身不传输模型；如果已启用同步后调用 `./rebuild` 的 Git hook，拉取触发该 hook 时也会准备模型。没有模型或库加载失败时，方案仍可用，但不会重排。手工实验编译与独立回放见 [Nova 实验说明](../experiments/nova-lm/README.md)。
