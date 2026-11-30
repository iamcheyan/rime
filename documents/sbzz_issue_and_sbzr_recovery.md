# Rime 故障排查与修复手册：彻底卸载 sbzz、恢复 sbzr 及 macOS 维护指南

## 1. 事故现象回顾

在近期尝试引入/测试 `sbzz`（声笔自整）后，系统输入法在 macOS 环境下发生严重故障：
- 切换到输入法后立即无法打字，打字无任何候选词弹出，按键直接穿透或无响应。
- 即使更新代码、尝试删除 `sbzz` 或运行 `./rebuild`，输入法依然处于瘫痪状态，完全无法输入中文。

---

## 2. 根本原因深度分析

本次故障并非单点错误，而是由 **Lua 运行时异常** 与 **macOS 平台 Rime 编译部署断层** 两个独立问题叠加形成的致命连锁反应：

```
+-------------------------------------------------------+
| 原因一：sbzz 方案内部 Lua 脚本崩溃                    |
| - postpone.lua:92: 未定义 inf 变量 (nil)               |
| - 触发 "attempt to compare nil with number" 异常       |
| - 候选词过滤链中断，候选词数归 0 (num_candidates: 0)   |
+-------------------------------------------------------+
                           │
                           ▼ (用户尝试修复/重构)
+-------------------------------------------------------+
| 原因二：./rebuild 脚本在 macOS 下部署链条断裂         |
| - 脚本开头执行 rm -rf build/ (物理删除全部二进制索引) |
| - macOS 默认 PATH 中无独立 rime_deployer CLI 工具      |
| - 导致 build/ 目录丢失，缺少 .table.bin / .prism.bin   |
+-------------------------------------------------------+
                           │
                           ▼ (最终故障表现)
+-------------------------------------------------------+
| 无论切换到 sbzz 还是 sbzr，底层引擎均无法加载字典     |
| 全局输入法彻底瘫痪，完全不能出字                      |
+-------------------------------------------------------+
```

### 2.1 原因一：`sbzz` 方案自身的 Lua 运行时崩溃
- **问题代码**：`sbzz.schema.yaml` 启用了 `sbxlm` 模块的后置过滤器 `lua_filter@*sbxlm.postpone`。在 `lua/sbxlm/postpone.lua` 第 92 行：
  ```lua
  if (env.known_candidates[text] or inf) < length then
  ```
- **崩溃机理**：`inf` 变量在 Lua 环境中未预先定义（其值为 `nil`，而非数值类型的无穷大 `math.huge`）。
- **影响**：每次按键请求候选词时，`librime-lua` 立即抛出严重异常：
  ```text
  LuaTranslation::Next error(2): attempt to compare nil with number
  ```
  过滤流程中途暴毙，候选词列表直接归零（`num_candidates: 0`），导致无法出字。同时，在 `lua/sbxlm/auto_length.lua` 中也存在相同隐患。

### 2.2 原因二（致命核心）：`./rebuild` 清空构建目录后 macOS 未执行重新编译
- **致命机制**：`./rebuild` 脚本在清理阶段会执行 `rm -rf "$BUILD_DIR"`，将已编译的二进制词库（`*.table.bin`）、Prism 索引（`*.prism.bin`）以及合并配置 `default.yaml` 彻底删除。
- **macOS 平台断层**：
  - 在 Linux 发行版上，系统包通常自带 `rime_deployer` 命令行工具，脚本可自动完成编译部署。
  - 在 macOS 下（使用 Fcitx5-macOS），`librime.so` 嵌入在 `~/Library/fcitx5/lib/fcitx5/` 中，系统 PATH 中**没有全局的 `rime_deployer` 命令**。
  - 原脚本在 macOS 下仅打印一行提示（“redeploy manually to generate the build directory”），未能自动完成编译。
- **后果**：整个 `build/` 目录彻底变空。**没有 `build/sbzr.table.bin`、`build/sbzr.prism.bin` 和 `build/default.yaml`，无论切换到哪个方案（包括原先完好的 sbzr），Rime 核心引擎都完全没有可加载的底层字典和索引，直接锁死或无响应。**

---

## 3. 修复措施与彻底解决

针对上述问题，本仓库已完成全套清理、修复与平台加固：

### 3.1 彻底清理与卸载 `sbzz`
1. 物理删除所有 `sbzz` 相关的词典与方案源码：
   - `sbzz.base.dict.yaml`（92 万行冗余词典）
   - `sbzz.dict.yaml`
   - `sbzz.schema.yaml`
   - `sbzz.custom.yaml`
   - `sbzz.fixed.txt`
   - `sbzz.txt`
   - `documents/sbzz_dictionary_optimization.md`
2. 还原 `default.custom.yaml`，确保方案列表纯净并以 `sbzr`（声笔自然）为绝对主入口：
   ```yaml
   patch:
     schema_list:
       - schema: sbzr
       - schema: sbzr_mix
       - schema: jaroomaji
     var/previously_selected_schema: sbzr
   ```
3. 清理 `user.yaml`，剔除 `sbzz` 记录，锁定当前活动方案为 `sbzr`。

### 3.2 修复 Lua 核心库与 sbxlm 隐患
- 在 `lua/lib.lua` 顶层注入全局 `inf = math.huge`，并在 `lua/sbxlm/postpone.lua` 与 `lua/sbxlm/auto_length.lua` 头部显式定义 `local inf = math.huge`，彻底消除空指针数值比较异常。

### 3.3 补全 macOS 原生部署工具链 (`scripts/rime-deploy.c`)
针对 macOS 下缺失独立 `rime_deployer` 的问题，在 `scripts/rime-deploy.c` 中实现了一个零外部依赖的轻量编译工具：
- 解决 Fcitx5-macOS 对 `_f5m_is_linear_layout` 等专有符号的依赖。
- 动态加载 `~/Library/fcitx5/lib/fcitx5/librime.so`，直接调用 Rime 原生 C API 完成方案编译部署。
- 修改 `rebuild` 脚本：每次运行 `./rebuild` 时，若处于 macOS 环境，脚本会自动通过 `clang` 编译并调用 `scripts/rime-deploy`，自动产出完整的 `build/` 目录二进制文件。

### 3.4 部署并验证 `sbzr`
- 成功重新编译生成全套 `build/` 产物（`sbzr.table.bin`、`sbzr.prism.bin`、`jaroomaji.*` 等）。
- 重启 macOS `Fcitx5.app` 进程，加载全新构建的二进制缓存。
- 通过测试程序进行模拟打字验收：
  - 输入 `nh`：正常展现字词候选。
  - 输入自然码声笔编码 `nihc`：第一页首选准确命中 `你好`，Nova GPT-2 神经模型重排运作正常。

---

## 4. macOS 下维护 Rime 与 Fcitx5 的关键注意事项

为了防止未来再次遇到“切换方案后无法打字”或“rebuild 后输入法变空”，在 macOS 环境下维护请特别注意以下规范：

### 4.1 核心原则：绝不能让 `build/` 目录处于空状态
- Rime 是预编译型输入法框架。YAML 文件（如 `sbzr.schema.yaml`、`dicts/*.yaml`）只负责源码定义，**输入法打字时必须且仅读取 `build/*.bin` 二进制产物**。
- 如果手动或脚本删除了 `build/` 目录，必须**立刻**触发部署生成新的 `.bin` 文件，否则任何按键都会直接失效。

### 4.2 macOS 下的正规重建命令
- **首选方法**：在仓库根目录直接运行 `./rebuild`。
  - 现在 `./rebuild` 已集成了 macOS 本地自动部署逻辑，会自动检查并编译生成全部 `build/` 产物，并清理临时缓存。
- **次选方法（图形界面）**：
  1. 点击顶部菜单栏的 Fcitx5（小企鹅）图标；
  2. 选择「输入法特殊功能（Input Method Special Action）」；
  3. 点击「重新部署（Redeploy）」。

### 4.3 配置文件修改规范（重要）
- **禁止恢复 `default.yaml`**：用户目录下的 `default.yaml` 每次部署都会被 librime 视作旧版本残留移入 `trash/`。所有方案列表和全局热键修改必须写入 `default.custom.yaml` 的 `patch:` 中。
- **词条添加一律使用工具**：快捷词请使用 `./add-word <词条> [编码] [权重]`，自动计算声笔编码并追加至 `sbzr.shortcut.dict.yaml`。

### 4.4 故障自检与急救指南
如果在使用过程中发现按键无候选词或输入法不响应，按以下步骤定位：

1. **检查 Fcitx5 运行状态**：
   ```bash
   /Library/Input\ Methods/Fcitx5.app/Contents/bin/fcitx5-remote -n
   # 正常应输出 rime
   ```
2. **检查 `build/` 是否有二进制产物**：
   ```bash
   ls -la build/
   # 必须包含 sbzr.table.bin、sbzr.prism.bin、default.yaml
   ```
3. **若 `build/` 为空或损坏，一键修复**：
   ```bash
   ./rebuild
   ```
4. **平滑重启输入法**：
   ```bash
   killall Fcitx5 && open -a "/Library/Input Methods/Fcitx5.app"
   ```
