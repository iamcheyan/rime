# Rime 声笔自然配置 / 三语织 · 在线输入法

> 一个以「声笔自然」双拼顶功为核心，支持中日英混输、多端同步的 Rime 输入法配置方案。
> 配套浏览器扩展「三语织 · 在线输入法」，在浏览器本地使用 Rime 词库。

---

## 官网与文档

官网源码位于 `site/`。项目文档以本 README、`documents/` 和 `windows/README.md` 中的 Markdown 为准。公开指南由 GitHub Actions 构建为静态 HTML。

本地预览可运行 `python3 -m pip install Markdown==3.9`，然后运行 `python3 site/build.py dist/site` 和 `python3 -m http.server --directory dist/site`。

## 核心特性

| 特性 | 说明 |
|------|------|
| **双拼 (sbzr)** | 自然码双拼 + 顶功笔画，字词分离、自动上屏 |
| **全拼 (sbzr_pinyin)** | 使用同一套词条的普通全拼方案，可与双拼快速切换 |
| **混输 (sbzr_mix)** | 中文、日语罗马字、英文按输入特征自动路由 |
| **三语织 · 在线输入法** | 网页输入与词库编辑，使用同一份 WebExtension 源码 |
| **动态调频** | Lua 脚本 `dynamic_freq.lua` 实现用户习惯权重动态调整 |
| **多端同步** | Rime 原生同步 + 扩展反馈，形成词频闭环 |

---

## 输入方案

### 声笔自然 (sbzr) — 主力方案

- **编码结构**：声母 + 韵母 + 笔画（首笔 + 次笔）
- **声母**：平翘合并（`z` = z/zh, `c` = c/ch, `s` = s/sh），零声母 `v`
- **韵母**：标准自然码双拼布局
- **笔画**：`a`折 `e`横 `u`撇 `i`竖 `o`点

**单字**：`声母 + 韵母 + 首笔 + 次笔`（如：就 `jqoe`）
**二字词**：`字1声 + 字1韵 + 字2声 + 字2韵`（如：关系 `grxi`）
**三字词**：`字1声 + 字2声 + 字3声 + 字3韵`（如：示范区 `sfqu`）
**多字词**：`字1声 + 字2声 + 字3声 + 末字声`（如：中华人民共和国 `zhgg`）

> 详细编码规则见 [`documents/sbzr_encoding_rules.md`](documents/sbzr_encoding_rules.md)

### 全拼与双拼切换

方案菜单里共有五项：**双拼**、**全拼**、**混输**、**日语**、**英文**。

- `Ctrl+Shift+P`：双拼 ⇄ 全拼来回切换
- `Ctrl+,`：回到双拼
- `Ctrl+.`：切到日语
- `F4`／方案选单：手动挑选任意方案

双拼与全拼共享同一套词条来源与权重；全拼视图也接受四字及以上词语的声笔共同缩写。日语和英文方案保持独立。

#### 记住自造词

在 `sbzr` 或 `sbzr_pinyin` 中，一次上屏整段自造词，或连续上屏其中的字，都会记入该方案的本地用户词。例如一次打出「分桶」，或先上屏「分」再上屏「桶」，之后输入连续编码（双拼 `ffuots`、全拼 `fentong`）会优先显示「分桶」。全拼与双拼一样会把提交过的整词写入各自的用户词库。快捷键仍可在双拼与全拼之间切换；每个方案按自己的输入编码检索。学习记录保存在 Rime 用户目录的 `sbzr_user_phrases.userdb`，不写入仓库静态词库。

### 混输 (sbzr_mix)

在同一方案内按输入特征自动路由：

- 纯小写英文 → 英文候选
- 日语罗马字 → 日语候选（如 `konnichiha` → こんにちは）
- 中文编码 → 双拼词库

混输是独立方案，不与双拼/全拼共用组合状态；需要提升候选优先级时可切换回单一语言方案。

### 日语罗马字 (jaroomaji)

- 支持平假名/片假名切换（Shift + 输入强制片假名）
- `-` 键或 `L` 键作为伸ばし棒（长音）

---

## 项目结构

```
.
├── sbzr.schema.yaml              # 双拼
├── sbzr_pinyin.schema.yaml       # 全拼
├── jaroomaji.schema.yaml         # 日语罗马字方案
├── easy_en.schema.yaml           # 英文输入方案
├── sbzr.custom.yaml              # 声笔自然本地补丁
├── default.custom.yaml           # 全局方案列表与快捷键
├── sbzr.dict.yaml                # 双拼主词典入口（import_tables 聚合）
├── sbzr_pinyin.dict.yaml         # 全拼词典入口（导入 generated 表）
├── rime.lua                      # Lua 入口（注册各过滤器与翻译器，依赖 librime-lua）
│
├── lua/
│   ├── dynamic_freq.lua          # 动态调频：用户选词提升（需 librime-lua）
│   ├── length_priority.lua       # 候选按字数排序，短词优先
│   ├── en_switch_filter.lua      # 英文候选开关过滤
│   ├── single_code_filter.lua    # 单码过滤
│   ├── zdy_translator.lua        # 自定义优先级翻译器
│   └── *_ascii_translator.lua    # 西文/大小写翻译器
│
├── rime-data/        # 在线输入法与共享词库
│   ├── dicts/                    # 词库源文件（与 Rime 共用）
│   │   ├── sbzr.len1.dict.yaml   # 核心单字
│   │   ├── sbzr.len2.dict.yaml   # 二字词
│   │   ├── sbzr.extended.*       # 扩展词库（地名、成语、诗词等）
│   │   ├── sbzr.userdb.*         # 用户习惯词库
│   │   └── zdy.dict.yaml         # 手动自定义词
│   ├── dicts.en/                 # 英文词典
│   ├── dicts.jp/                 # 日语词典
│   ├── shared/                   # 扩展核心模块
│   └── sync/                     # 同步数据目录
│
├── scripts/                      # 维护脚本
│   ├── export-dynamic-freq.py    # 导出动态频次
│   ├── import-dynamic-freq.py    # 导入动态频次
│   ├── reformat_dict.py          # 词库格式标准化
│   └── ...
│
├── documents/
│   └── sbzr_encoding_rules.md    # 声笔自然编码规则详解
│
├── push                          # Git 同步脚本（提交当前分支）
├── pull                          # Git 同步脚本（强制拉取当前分支）
└── sync.sh                       # Rime 同步触发脚本
```

---

## 快捷键

| 按键 | 功能 |
|------|------|
| `Tab` / `Shift+Tab` | 候选翻页 |
| `,` / `.` | 候选翻页 |
| `[` / `]` | 候选翻页 |
| `Shift+BackSpace` | 清空当前编码 |
| `Space + 1~5` | 选词（页大小 6） |
| `Ctrl+grave` / `F4` | 方案选单 |
| `Ctrl+Shift+Z` / `Alt+,` | 直接切换到中文 `sbzr` |
| `Ctrl+Shift+J` / `Alt+.` | 直接切换到日语 `jaroomaji` |
| `Shift_L/R` | inline_ascii 西文切换 |

---

## 三语织 · 在线输入法

从 [GitHub Releases](https://github.com/iamcheyan/rime/releases) 下载构建包。插件源码在 `extension/src/`，Rime 共享词库在 `rime-data/`；插件只收录 `sbzr` 双拼与 `sbzr_pinyin` 全拼。

- **Chrome / Edge**：同一个 ZIP，解压后在 `chrome://extensions` / `edge://extensions` 开启开发者模式，加载解压目录。
- **Firefox 140+**：未签名测试包。在 `about:debugging#/runtime/this-firefox` 临时载入 ZIP；正式安装需要 Mozilla 签名。
- **Safari**：ZIP 是 Xcode 转换输入，不是已签名安装包。在 macOS 解压后运行 `xcrun safari-web-extension-converter --macos-only <解压目录>`，用 Xcode 构建并在 Safari 设置启用。Safari 上还需授权目标网站。

本地构建：`python3 extension/build.py --platform windows --browser edge`（平台支持 `windows`、`macos`、`linux`；浏览器支持 `chrome`、`edge`、`firefox`、`safari`），输出到 `dist/webime/`。脚本递归读取两个 Rime 方案的 `import_tables`，按权重去重，每个编码默认保留 6 个候选、最多 60000 个编码。`Ctrl+Shift+P` 在双拼与全拼之间切换，空格提交首选候选；发布包不包含日语、英文、用户词频或 Native Host。

使用 Python 3.10+ 和 PyYAML 构建。浏览器按码表精确查词。桌面 Rime 的 Lua、整句算法与模型不随包分发。

---

## 维护流程

```bash
# 更新并保留本地提交/修改
git fetch origin
git rebase origin/main

# 只提交明确相关的文件
git add <specific-files>
git diff --cached --check
git commit -m "描述修改"
git push origin main

./sync.sh                   # 触发 Rime 同步
```

---

## 选择安装语言

如果你已有其他 Rime 输入配置，可把本仓库克隆到普通目录后运行安装脚本；脚本不会把仓库的全局 `default.custom.yaml` 覆盖到用户目录，也不会替换已有方案文件。

```bash
./scripts/install.sh
```

交互菜单可选全部、仅中文、仅英文或仅日文。命令行也可直接指定：

```bash
./scripts/install.sh --language japanese
./scripts/install.sh --language chinese --skip-model
./scripts/install.sh --language english --dry-run
```

- 中文选项安装 `sbzr` 双拼与 `sbzr_pinyin` 全拼；日语选项安装 `jaroomaji`；英文选项安装独立的 `easy_en`；方案列表不再包含旧的 `sbzz` 或 `sbzr_mix`。
- 中文和日文模型默认安装；`--skip-model` 只装方案和词库。Windows 不在本机编译：安装器把仓库里已固定的 x64 小狼毫模块（`windows/artifacts/`）连同 `libc++.dll`、`libunwind.dll` 写入用户目录，并下载对应的 GGUF 权重。需要 Lua 5.4 的 x64 小狼毫。
- 安装前先核对要写入的 Rime 用户目录。可用 `--frontend fcitx5|ibus|squirrel|weasel` 和 `--rime-dir PATH` 指定前端和目标；`--dry-run` 只列计划，不创建目录、不下载模型或更改文件。
- `default.custom.yaml` 若已有内容，只向 `patch.schema_list` 追加选中的方案 ID。已有其他选项、热键与方案顺序不变；默认方案不会切换。已有同名但内容不同的方案/词库文件会让安装中止，不会覆盖。
- 不复制仓库的用户库、快捷词、自定义词、学习数据或设备同步内容。日语会带上自身所需的静态词库，以及 Rime schema 声明的英文依赖；独立 `easy_en` 方案仍只在选择英文或全部时加入菜单。
- Linux 默认调用 `rime_deployer --build`，不终止或重启 Fcitx5/IBus；Windows/macOS 若没有可用的自动部署命令，请从前端菜单重新部署。`--no-deploy` 可只复制文件。

### Linux (Fedora)

```bash
# 1. 安装依赖
sudo dnf install librime-tools fcitx5-rime

# 2. 克隆配置
git clone https://github.com/iamcheyan/rime.git ~/.local/share/fcitx5/rime

# 3. 部署
rime_deployer --build ~/.local/share/fcitx5/rime

# 4. 重启 fcitx5
fcitx5-remote -r
```

### macOS

```bash
# 使用 Squirrel (鼠须管)
git clone https://github.com/iamcheyan/rime.git ~/Library/Rime
# 重新部署即可
```

### Windows

```bash
# 使用 Weasel (小狼毫)
git clone https://github.com/iamcheyan/rime.git %APPDATA%\Rime
# 重新部署即可
```

---

## 词库维护约定

1. **修改位置**：优先在 `rime-data/dicts/` 下修改对应文件
2. **新增词库**：在 `sbzr.dict.yaml` 的 `import_tables` 中注册
3. **快捷添加**：通过扩展编辑器添加的词组存入 `sbzr.shortcut.dict.yaml`，基准权重 `2000`
4. **编码标准**：单字两码双拼遵循 `resource/常用字全拼拼音.yaml` 中的最高权重读音

---

## License

Apache License 2.0
