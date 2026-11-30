# 全拼 Nova 实验与 A/B

本轮只在隔离沙箱验证，不改动 `/home/tetsuya/rime`，也不合并 `main`。目标是回答两件事：全拼能不能使用同一套 Nova，和双拼相比行为与成本差在哪里。

## 结论

全拼可以接入同一个上下文 Nova，但它的作用面比双拼窄：

- 只重排**覆盖整段输入**的中文候选组。全拼不会像双拼那样生成额外组句候选。
- 没有近期前文时，少于 4 个汉字的候选组不评分；因此普通两字词不会因为“模型开着”而改序。
- 有前文时最多比较 4 个候选；没有前文时最多 12 个。
- 输入中间态（4 键）不评分，至少 5 键后才开始；这避免把未完成的拼音候选提前重排。
- 双拼原有路径未改变：四键起、偶数键、可选组句候选，行为与之前一致。

## 改动

- `lua/sbzr_nova_rank.lua`
  - 全拼不再被“偶数键”条件挡掉。
  - 全拼不做组句解码；`long` 始终为 false。
  - 全拼最低评分码长为 5。
  - 全拼不再因为第一个候选不是汉字而提前停止收集，改为缓存前 12 个候选后统一过滤评分。
- `sbzr_pinyin.schema.yaml`
  - 增加 `sbzr_nova_on` 开关、`lua_filter@*sbzr_nova_rank`、`Ctrl+Shift+F8` 切换。
  - 模型仍从公共的 `sbzr-nova-local/runtime.txt` 加载，不需要第二份权重。

## 隔离环境

- 沙箱：从当前工作分支复制，限制菜单为 `sbzr` / `sbzr_pinyin`。
- 模型：Nova v1 `gpt2.gguf`（SHA-256 `b72e0c…1708e3`），原生模块为本轮源码编译。
- Rime：系统 `rime_deployer` + `librime-lua`，回放器 `/tmp/rime-nova-context-replay`。
- 验证批次期间系统负载约 1.8–6.0（同机还有其它 agent 任务），因此延迟取多次运行范围，不与空闲基准混算。

复跑（示意）：

```bash
LAB=~/.cache/rime-temp-builds/pinyin-nova-patch.qrdwdt
printf 'dengshangshandingkeyikaikuo\n@commit\nshiye\n' |
  RIME_REPLAY_SPACE_COMMIT=1 RIME_REPLAY_KEY_TIMES=1 \
  /tmp/rime-nova-context-replay "$LAB" /usr/share/rime-data sbzr_pinyin
```

## A/B 结果

同一批语料，分别用全拼和双拼。默认开关为开；`@toggle` 切到关。

| 方案 | 前文 | 目标 | 模型关 | 模型开 | 结果 |
|---|---|---|---|---|---|
| 全拼 | `dengshangshandingkeyikaikuo` → 登上山顶可以开阔 | `shiye` | 事业 | **视野** | 6/6 开为视野；6/6 关为事业 |
| 全拼 | `biyehoukaishizijide` → 毕业后开始自己的 | `shiye` | 事业 | 事业 | 6/6 均为事业（目标本来就第一） |
| 全拼 | 无前文 | `shiye` | 事业 | 事业 | 相同；两字词不评分 |
| 全拼 | 无前文 | `xiabanlushang` | 下班路上 | 下班路上 | 相同；只有一个覆盖全码的候选，等于不重排 |
| 双拼 | 无前文 | `siye` | 事业 | 事业 | 相同；少于四字候选不评分 |
| 双拼 | 毕业后开始自己的 | `siye` | 事业 | 事业 | 目标原本第一；开关均 6/6 |
| 双拼 | `dgshsjdy`（开模型时首选“登上山顶”） | — | 首选错误 | 首选“登上山顶” | 双拼原有组句路径仍在 |

关闭再开启模型会清空前文；随后 `shiye` 回到无前文顺序（事业），说明开关与上下文清理生效。

## 延迟与内存

全拼目标键（有前文、模型开）多次运行：

- 常见 20–38 ms；同一批次在系统负载升高时出现 0.67–2.17 s 的尖峰。
- 空格提交本身 0.1–0.3 ms。
- 无前文、两字词：0.1–0.3 ms，和关模型一致。

双拼（同一批次）：

- 目标键常见约 16–40 ms，同样出现约 0.7–1.5 s 尖峰；说明尖峰主要来自同机负载，而不是全拼接入逻辑。
- 关模型时约 0.1–0.3 ms。

进程最大 RSS（含引擎和模型加载）：

- 全拼开模型：190.7–205.9 MB
- 全拼关模型：190.6 MB
- 增量约 0–15 MB，权重按需映射；不能当作完整常驻内存承诺。

## 安装、切换与空格提交

在全新隔离用户目录执行：

```bash
python3 scripts/install-rime.py --language all --skip-model --no-deploy --rime-dir "$LAB/user"
rime_deployer --build "$LAB/user" /usr/share/rime-data "$LAB/user/build"
```

结果：

- 菜单为 `sbzr`、`sbzr_pinyin`、`sbzr_mix`、`easy_en`、`jaroomaji`。
- `Ctrl+Shift+P`：`sbzr` ↔ `sbzr_pinyin` 双向通过；全拼下 `xbls` → 下班路上；返回双拼 `siye` → 失业/视野/实业/事业。
- 直接空格提交：全拼 `nihao` → 你好、`xiabanlushang` → 下班路上；混输 `nihon` → 日本、`hello` → hello；日语 `nihon` → 日本；英文 `hello` → hello。
- 安装器 7 项测试通过；全拼安装包包含 `lua/sbzr_nova_rank.lua` 和 `lua/sbzr_nova_sentence.lua`。

## 未验证 / 限制

- 没有在 Fcitx5 图形界面或日用目录验收；没有改动日用配置。
- 日语模型未在本分支构建或启用，只验证了日文/英文方案在模型关闭时的候选未回归。
- 全拼没有新增组句候选，因此长拼音只重排“同码候选组”；若只有一个覆盖全码的候选，模型不会改变结果。
- 延迟尖峰来自共享机器负载，尚未在空闲设备上复测，不能作为固定性能承诺。

## 复测一：低负载窗口的延迟分布

测量条件：4 vCPU；运行窗口 `/proc/loadavg` 为 **1.39–1.95**；同机另有 magpie 等服务，`vmstat` 采样 CPU 空闲约 96–97%。每档 30 个独立 Rime 进程，每个进程先输入并确认同一前文，再输入同一目标键；因此每档包含一次“首次推理”成本，不是同一进程内的重复热键。

命令模式：

```bash
printf 'biyehoukaishizijide\n@commit\nshiye\n' |
  RIME_REPLAY_KEY_TIMES=1 /tmp/rime-nova-context-replay "$LAB" /usr/share/rime-data sbzr_pinyin
```

| 方案 | 模型 | n | p50 (ms) | p95 (ms) | max (ms) | >20 ms |
|---|---|---:|---:|---:|---:|---:|
| 全拼 `sbzr_pinyin` | 开 | 30 | 26.89 | 58.56 | 65.31 | 30/30 |
| 全拼 `sbzr_pinyin` | 关 | 30 | 0.10 | 0.13 | 0.18 | 0/30 |
| 双拼 `sbzr` | 开 | 30 | 13.30 | 51.30 | 52.49 | 5/30 |
| 双拼 `sbzr` | 关 | 30 | 0.23 | 0.29 | 0.31 | 0/30 |

结论：低负载下没有再次出现 1–2 秒尖峰；最大值约 65 ms（全拼）和 52 ms（双拼）。全拼中位数约为双拼的两倍，因为每个样本都是一次新的模型首次评分。此前的秒级尖峰与 load 6 左右的后台争用同时出现，属于环境问题；低负载剩余的是推理基线加调度抖动，不是会话级卡死。

已尝试但不能采用的优化：

- 线程数从 4 降到 2：同条件 30 次，p50 27.55、p95 466.80、max 890.61 ms，尾部更差。
- 线程数升到 6：p50 1403.32、p95 2256.07、max 2925.74 ms，明显过载。
- 保持 4 线程，并维持现有约束：只收集覆盖整段输入的候选、上下文时最多 4 个、先缓存后统一评分。没有采用会牺牲“视野”这类第 4 候选的 2 候选上限。

## 复测二：双拼固定流与提交流验收

在五方案隔离安装目录上执行，模型文件通过 `sbzr-nova-local/runtime.txt` 加载。

| 检查 | 结果 |
|---|---|
| 安装器单元测试 | 7/7 |
| `Ctrl+Shift+P` 双拼→全拼→双拼 | 1/1 |
| 空格直上屏：全拼 `nihao`、`xiabanlushang`；混输 `nihon`、`hello`；日语 `nihon`；英文 `hello`；双拼 `siye` | 7/7 |
| 双拼无前文 `siye`（开/关） | 2/2 首选“事业” |
| 双拼“毕业后开始自己的”+ `siye`（开/关，各 6 次） | 12/12 均提交“事业” |
| 双拼“登上山顶可以开阔”长码 + `siye`（开，6 次） | 6/6 提交“视野” |
| 全拼“登上山顶可以开阔”+ `shiye`（开/关，各 6 次） | 开 6/6“视野”；关 0/6“视野”，均“事业” |
| 全拼“毕业后开始自己的”+ `shiye`（开/关，各 6 次） | 12/12“事业” |

双拼长码 `dgshsjdykeyiklko` 在开模型时首选“登上山顶可以开阔”，关模型时该码首选错误；因此双拼的“同前文开/关”只对能够稳定提交的前文做严格 A/B，长码部分只记录开模型行为，不伪造关模型同文对照。

## 复测三：工作分支远端事实

- 分支：`integration/sbzr-context-fullpinyin`
- 复测时本地 HEAD：`2e22536ea7e3ccb8879e9a455bed75269355b4b6`
- 复测时远端 HEAD：`91a218d9c11cde387dd935cd83cc96453f3572dd`
- 本报告随后作为一个 docs 提交追加在分支顶端；远端 CI 会再次规范化提交身份，远端 SHA 可能变化。以 `ls-remote` 和 `diff --quiet` 的结果为准。
- 本地与远端：提交号不同，**工作树内容逐字节一致**（`git diff --quiet HEAD origin/...` 返回 0）。远端分支由仓库 CI 规范化作者身份后强制更新，因此 SHA 与本地不同；这是该仓库既有行为。
- 远端相对 `origin/main` 的 5 个提交：
  1. `fede9f8` refactor(schema): rename schemes to 双拼/全拼/日语/英文
  2. `81838a2` feat(schema): restore 混输 and finalize five-scheme menu
  3. `c19cb9e` Merge latest origin/main into five-schema integration
  4. `c039091` fix(mix): prioritize usable Chinese, Japanese and English candidates
  5. `91a218d` feat(nova): add contextual reranking to full pinyin and record A/B
- 本轮新增到分支的提交是 `91a218d` 的内容：全拼 Nova 接入、全拼候选收集修正、本报告。此前四个提交来自五方案整合与混输修正。

复验命令：

```bash
git -C ~/development/rime-final-integration fetch origin
git -C ~/development/rime-final-integration rev-parse HEAD
git -C ~/development/rime-final-integration ls-remote origin refs/heads/integration/sbzr-context-fullpinyin
git -C ~/development/rime-final-integration diff --quiet HEAD origin/integration/sbzr-context-fullpinyin; echo $?
```
