# Goal: 声笔自然词库质量（排序 + 高频补词）

> 自包含任务书。执行代理不需要聊天记录。
> 仓库：本仓库，方案 `sbzr`。编码是声笔自然，不是全拼，也不是普通自然码。
> 做完后按第 8 节自行验收。任一硬门槛失败，结论就是失败，不得写成「已优化」或「可以试用」。
> 背景调查：`documents/sbzr_lexicon_quality_plan.md`。与本文冲突时以本文为准。

## 0. 交付什么

用户的两个抱怨：

1. 词在库里，但常用的排得很靠后。
2. 常用词根本没有，只能一个一个手补。

本 goal 只做中文 `sbzr` 的这两件事。做完应达到：

- 第 8 节的固定探针在**隔离部署**的真实候选里过线，不是只在 YAML 里把权重改大。
- 新增词是高频缺口，几千条，不是把雾凇腾讯库或已卸下的 rimeice 长词挂回来。
- 手补快捷词仍然压过新层。个人 userdb、`sync/`、正在使用的输入法目录都不要改。

日语 `jaroomaji`、中文 GPT-2、青简模型、四码后再加笔画，都不是本 goal。不要改它们。

## 1. 先复核这些事实，再改文件

编码见 `documents/sbzr_encoding_rules.md`。词组主码：

| 词长 | 公式 |
| --- | --- |
| 二字 | 声1 韵1 声2 韵2 |
| 三字 | 声1 声2 声3 韵3 |
| 四字及以上 | 声1 声2 声3 末字声 |

平翘合并：`zh/ch/sh` → `z/c/s`。零声母是 `v`。这不是普通自然码（普通自然码里 `zh` 是 `v`）。

`sbzr.schema.yaml` 里 `max_code_length: 0`、`enable_completion: false`。打 N 个键只匹配编码长度正好为 N 的条目。四码首选就是这个码上排序最高的条目。

当前 `sbzr.dict.yaml` 的 `import_tables` 顺序（2026-11-29）：

```text
sbzr_common34
sbzr_extra
sbzr.shortcut
sbzr.userdb
sbzr.userdb.full
sbzr.full                 # 约 35 万，权重中位 1102，三字和四字
sbzr.common-frequency     # 约 2.9 万，权重 5000–9998
sbzr.core-twochar
sbzr.single
base                      # 约 46 万，权重中位 2000
len1 / len1.full          # 单字，码长 2
地名、日本专名、多音、联想、诗词、物种
chengyu
sbzr.rimeice.1-2字
```

`sbzr.rimeice.3字`、`4字`、`5字+` 已不在入口里。不要挂回去。

librime 当前源码对**不含空格的编码**去重规则是：同一个 `(词面, 编码)` 只保留**先收集到的那一条**，后面的同键行被丢掉。见 `EntryCollector::DeduplicateEntries` 的注释：「keeping the first occurrence」。声笔码 `womf` 这种没有空格，适用这条规则。因此：

- 把常用层放在 `sbzr.full` **后面**时，已经在 `sbzr.full` 里出现过的 `(词面, 编码)` 不会改用常用层的更高权重。
- 2026-11-29 测量：`common-frequency` 的 25000 个词面里，有 4813 个已经出现在更早的 `sbzr.full` 中。这些行的 5000 以上权重可能根本没进码表。
- Chrome 扩展 `shared/sbzr-core.js` 的 `addCodeEntry` 相反：同一词码保留**更大的权重**。所以扩展和 Rime 会不一致。新层必须同时满足两边：Rime 里新层比 `sbzr.full` 和 `base` 更早导入；扩展里新层权重大于这些大表。

扩展目前默认只加载 `sbzr.single`、`base`、`sbzr.common-frequency`（`shared/dicts.js` 的 `TABLES`）。它不加载 `sbzr.full`。验收要分别报 Rime 候选和扩展的 max-weight 排序。

中文 Nova GPT-2（`lua/sbzr_nova_rank.lua`）只重排「盖住整段输入、且是 4–32 个汉字」的候选，二字词和三字词直接跳过。本 goal 的探针以二字、三字为主。验收时在沙箱里把 `sbzr_nova_on` 的 `reset` 改成 `0`，避免长词被模型换位。这个改动只存在于沙箱副本，不要写回仓库里的 `sbzr.schema.yaml`。

`grammar.yaml` 指向 `zh-hans`，但本机没有 `.gram`。不要为了本 goal 去下载语法模型。

## 2. 红线

- 不运行 `./rebuild`、`./push`、`./pull`。这三份脚本会动正在使用的输入法。
- 不把文件复制进 `~/.local/share/fcitx5/rime`，也不在仓库目录里执行 `rime_deployer --build`。本仓库可能就是日用目录。部署只允许写到 `/tmp` 下的新目录。
- 不读、不改、不提交：`sync/`、`dynamic_freq.local.txt`、LevelDB、`*.userdb`、任何个人上屏记录。
- 不改键位、不改编码公式、不改 `resource/常用字双拼拼音.db`。
- 不用单字最高频读音给词组注音。`长` 在「生长」和「长度」里不是同一个码。新词的码只能来自雾凇那一行自带的上下文拼音，或从现有词库复制已有码。
- 不覆盖 `base.dict.yaml`、`sbzr.full.dict.yaml`、`chengyu.dict.yaml`、`sbzr.shortcut.dict.yaml` 的现有行。新词写入新文件。
- 不导入雾凇 `tencent.dict.yaml`、`41448.dict.yaml`，不恢复 rimeice 三字及以上大文件。
- 不改 `jaroomaji.schema.yaml`、`jaroomaji.dict.yaml`、`lua/jp_gpt2_rank.lua`、`lua/sbzr_nova_rank.lua`。
- 不把日本站名、在留手续词放进中文核心层。它们继续留在 `sbzr.extended.japan`，权重保持现有 1500–2600。
- 快捷词权重带 24000–25000 保持为用户钉住层。新层不得写到 12000 以上。
- 词组编码禁止用 `pypinyin` 的默认读音作为主路径。`scripts/gen_sbzr_dict.py` 只在雾凇行没有拼音时才会落到 `pypinyin`。本 goal 禁止那条退路：没有上下文拼音的行直接丢弃并计数。

## 3. 隔离验收环境

每次验收都从当前工作区重新做一份沙箱，不能沿用上一次的 `build/`。

```bash
SANDBOX="$(mktemp -d /tmp/sbzr-lexicon-XXXX)"
SHARED=""
for d in /usr/share/rime-data /run/current-system/sw/share/rime-data; do
  if [ -f "$d/default.yaml" ]; then SHARED="$d"; break; fi
done
test -n "$SHARED"
# 复制 schema、lua、opencc、词库 yaml、default.custom.yaml、rime.lua、punctuation、symbols、opencc 配置。
# 不要复制：sync/、build/、.git/、experiments/、models/、任何 *.userdb、dynamic_freq.local.txt。
# 在沙箱的 sbzr.schema.yaml 里把 sbzr_nova_on 的 reset 改成 0。仓库原文件保持 reset: 1。
rime_deployer --build "$SANDBOX" "$SHARED" "$SANDBOX/build"
```

候选来自这套沙箱的真实查询，空用户词库。优先编译并使用 `experiments/nova-lm/replay.c`：每行一个按键串，读出前 30 个候选。编译不了时，可以另写一个调用 librime C API 的小程序，但必须打印候选原文，不能只打印 YAML 权重。

另外写一个与 `addCodeEntry` 相同的离线排序（权重大者胜，同权重比先出现的 sequence），只加载 `dicts.js` 里 `defaultEnabled !== false` 的表，加上本 goal 新加的表。这是扩展侧名次。不要为了验收去改候选栏 UI，因此不需要开浏览器。

## 4. 阶段 0：冻结探针，先量基线

在改 `import_tables` 之前先跑一遍沙箱，把基线名次存下来。没有基线不得进入阶段 1。

### 4.1 必过 16 词

下表是主码。词面还有别的合法码时，那些码也必须保留在库里，但硬门槛只查主码。

| 词 | 主码 | 还要保留的已有码 |
| --- | --- | --- |
| 我们 | `womf` | |
| 这个 | `zege` | `zzge`、`zzg` |
| 可以 | `keyi` | |
| 现在 | `xmzl` | |
| 因为 | `ynwz` | |
| 所以 | `soyi` | |
| 如果 | `rugo` | |
| 已经 | `yijy` | |
| 自己 | `ziji` | |
| 没有 | `moyb` | `mzyb`、`myb` |
| 需要 | `xuyk` | |
| 问题 | `wfti` | |
| 应该 | `yygl` | |
| 设置 | `sezi` | |
| 文件 | `wfjm` | |
| 中国 | `zsgi` | `zsgo` |

`zzg`、`myb` 是三码，单独记录名次，不计入四码硬门槛。

### 4.2 另外 200 个二字词

从 `sbzr.common-frequency.dict.yaml` 生成，算法写死，避免换一批词：

1. 只取词面长度为 2、编码长度为 4、编码全是 `a-z` 的行。
2. 同一词面保留权重最大的一条；权重相同则编码字典序小的一条作为主码。其他码记入「必须保留」。
3. 按权重从高到低，权重相同按词面 Unicode 码点排序。
4. 去掉第 4.1 节的 16 个词面。
5. 取接下来的 200 条。

把这 216 条写成 `analysis/lexicon-quality/probes.tsv`，列：`id`、`text`、`code`、`set`（`mandatory` 或 `sample200`）、`baseline_rime_rank`、`baseline_ext_rank`。名次从 1 开始。不在前 30 个候选里记 `absent`。查询失败记 `error`，不得当成 `absent`。

### 4.3 30 个冷门对照

从 `chengyu.dict.yaml` 取编码长度为 4 的前 30 条成语（文件顺序，跳过空行和注释）。记录基线名次。它们用来证明冷门词没有被删掉，不是用来争首选。

### 4.4 缺失清单先冻结，后补词

克隆 `https://github.com/iDvel/rime-ice`，把 commit SHA 写进 manifest。只读 `cn_dicts/base.dict.yaml`。

1. 收集当前 `import_tables` 全部词面，做成集合 `have`。
2. 雾凇 `base` 里词面长度 2–4、权重是整数、拼音列非空、词面不在 `have` 里的行，按雾凇权重从高到低排序。
3. 取前 200 条写成 `analysis/lexicon-quality/missing-frozen.tsv`：`text`、`pinyin`、`ice_weight`。这个文件在补词之后不许改行、不许重排。
4. 若不足 200 条，有多少写多少，门槛按实际条数的 70% 向上取整。

## 5. 阶段 1：已有词的排序层

新文件：`sbzr.chrome.extension/dicts/sbzr.core-rank.dict.yaml`。

生成脚本：`scripts/build_core_rank.py`。每次运行覆盖这个 yaml，并写 `analysis/lexicon-quality/core-rank-manifest.json`（输入文件 SHA256、行数、权重最小和最大、生成命令）。

收录范围：

- 第 4.1 节 16 词的每一个已有合法码，包括三码。
- 第 4.2 节 200 词的主码，以及这些词面在 `common-frequency`、`base`、`sbzr.full`、`core-twochar`、`rimeice.1-2字` 里已经出现的其他码。
- `common-frequency` 里其余二字、三字，主码加上已有的其他码。不要收入四字及以上，也不要收入 `common-frequency` 以外的新词面。

去重键是 `(词面, 编码)`。权重：

- 在入选行里按词面取已有最大权重，映射到整数区间 **8000–11999**。
- 映射必须单调：原权重大的，新权重不得更小。相同原权重可以落在同一新权重。
- 映射公式写进脚本和 manifest。建议 `8000 + round(3999 * (log1p(w) - log1p(wmin)) / (log1p(wmax) - log1p(wmin)))`。`wmin`、`wmax` 取本层入选词面的原最大权重。
- 同一词面的所有码使用同一个新权重。
- 若两个不同词面映射后权重差小于 200，且原权重不同，把较低的一个再减到至少相差 200，但不得低于 8000。减完仍低于 8000 时，保持 8000，并在 manifest 里列出这组「一元词频拉不开」的词对。不要手写特例。

导入位置：插在 `sbzr.userdb.full` 之后、`sbzr.full` 之前。

```text
sbzr.shortcut
sbzr.userdb
sbzr.userdb.full
sbzr.core-rank          # 新增
sbzr.full
...
```

`sbzr_common34` 和 `sbzr_extra` 仍在快捷词之前，不要为了新层去调整这两份小表的整体顺序。写一个先导入者获胜的模拟器，对探针里每个 `(词面, 编码)` 找出实际生效的那一行来自哪个文件。

- 生效行来自 `shortcut`：这是用户钉住，探针记 `exempt_shortcut`，不判失败。
- 生效行来自 `common34` 或 `extra`，且词面属于探针：从那份小表删除这一行重复，把删除行记入 manifest 的 `removed_earlier_duplicates`。删除后，先导入者应变成 `core-rank`。不要删除该文件里的其他行。
- 生效行来自 `core-rank`：这是期望状态。

`shared/dicts.js` 的 `TABLES` 增加：

```javascript
{ path: 'dicts/sbzr.core-rank.dict.yaml', defaultEnabled: true, editorEnabled: false }
```

放在 `base` 那一项附近即可。扩展取最大权重，8000 以上会压过 `base` 的 2000 带和现有 `common-frequency`。不要把这个大表放进 Nova Editor 的可编辑列表。

阶段 1 不要新增词面。探针里原来 `absent` 的词，本阶段结束时可以仍然 `absent`。

## 6. 阶段 2：只补冻结清单里的高频缺口

使用 `scripts/gen_sbzr_dict.py`，不要另写编码器。调用时：

- `--sources base.dict.yaml`，不要带 `ext`、`tencent`、`others`、`41448`。
- `--min-weight` 取「新增词面数落在 3000–8000」的最大阈值。先从高阈值往下降，找到第一个使新增词面 ≥ 3000 的阈值；若该阈值下超过 8000，改为按雾凇权重取前 8000 个新词面。
- 修改或包裹这个脚本，使「雾凇行没有拼音」的条目计数后丢弃，不要调用 `pypinyin_text`。
- 输出到 `sbzr.chrome.extension/dicts/sbzr.gap-highfreq.dict.yaml`，不要写到脚本默认的 `sbzr.rimeice.dict.yaml`。
- 权重再映射到 **6000–7999**，单调，公式写入 manifest。不得 ≥ 8000，否则会在扩展的 max-weight 规则里压过核心层。

导入位置：紧跟 `sbzr.core-rank`，仍在 `sbzr.full` 之前。`dicts.js` 同样 `defaultEnabled: true`、`editorEnabled: false`。

编码器抽查，在写出最终文件之前做：

1. 从雾凇 `base` 与现有 `base.dict.yaml` 的词面交集中，按词面排序后每隔固定步长取 50 个。
2. 用雾凇拼音跑 `word_to_code`。
3. 生成码必须出现在该词面现有码的集合里。
4. 50 个里至少 48 个通过。失败则停止阶段 2，把不一致的词、拼音、生成码、现有码写入 `analysis/lexicon-quality/encoder-mismatch.tsv`。不得带病导入。

`missing-frozen.tsv` 的 200 条必须全部进入 gap 文件，除非编码器拒绝了那一条。被拒绝的条目标成 `encode_failed`，计入第 8 节的失败，不能悄悄换词。

## 7. 阶段 3：确认手补是例外，不是本 goal 的开发内容

在另一份空沙箱里打开现有的 `enable_user_dict: true` 和 `encode_commit_history: true`，不要改这两项的仓库默认值，除非下面的检查失败。

用真实 API 输入一个当前任何词表都不存在的四字组合，上屏，再输入同一编码。记录第二轮前 6 个候选里有没有这个词。

- 有：在 `documents/sbzr_advanced_usage_guide.md` 加一节，说明个人词打出来上屏一次就会进入本机用户库，`./add-word` 只用于要写进 Git、要固定码的专名。这一节不超过 40 行。
- 没有：只修用户词写入或读取，使上述往返通过。不要把测试词写进 `sbzr.shortcut` 或 `sbzr.userdb.dict.yaml`。修完后第 8 节的全部探针再跑一遍。

仓库里的 `sbzr.userdb.dict.yaml` 和 `sbzr.userdb.full.dict.yaml` 保持为空。

## 8. 验收

验收脚本：`scripts/lexicon_quality_accept.py`。它重建沙箱、查询候选、对比扩展排序、打印下面每一项，最后以进程退出码表示结论：全部通过为 `0`，否则为 `1`。

人工阅读 `analysis/lexicon-quality/ACCEPTANCE.md` 不能代替这个退出码。报告里要贴上脚本的原始 stdout，以及沙箱路径、`rime_deployer` 版本或 librime 版本、雾凇 commit、两个新 yaml 的 SHA256。

### 8.1 硬门槛

| 编号 | 检查 | 通过条件 |
| --- | --- | --- |
| A1 | 16 个主码，Rime 沙箱名次 | 每个是第 1 名。`exempt_shortcut` 除外，除外项必须在报告里逐条列出 |
| A2 | 16 个主码，扩展 max-weight 名次 | 每个是第 1 名 |
| A3 | `zzge`、`mzyb`、`zsgo` 这三个额外四码 | Rime 与扩展都是第 1 名 |
| A4 | sample200 的主码 | Rime 与扩展都在前 3 名。第 1 名如果不是目标词，第 1 名必须也在 `core-rank` 里，且其核心层权重不低于目标词 |
| A5 | 基线已经是第 1 名的 mandatory 与 sample200 | 新结果不得掉出第 1 名。掉出的每一条都算失败 |
| A6 | 30 个成语 | 每一条仍出现在该四码的前 30 个 Rime 候选里。允许名次变后，不允许消失 |
| A7 | `missing-frozen.tsv` | 至少 70%（200 条时为 140 条）在 Rime 沙箱里能打出，名次不限，但必须在前 30 名内。`encode_failed` 算未打出 |
| A8 | 阶段 2 之后重跑 A1–A5 | 不得比阶段 1 结束时退步。退步条数的上限是 0 |
| A9 | 先导入者获胜模拟 | 探针所用的 `(词面, 编码)` 生效行来自 `core-rank`、`gap-highfreq` 或 `shortcut`。来自 `sbzr.full` 或 `base` 即失败 |
| A10 | 编译 | 沙箱 `rime_deployer --build` 退出码 0，且 `build/sbzr.table.bin` 非空 |
| A11 | 快捷词 | `sbzr.shortcut.dict.yaml` 的 SHA256 与开工时一致。抽 10 条快捷词，Rime 名次仍是第 1 |
| A12 | 空用户库 | 沙箱中不存在 `*.userdb`，报告里的名次不是用户历史抬上去的 |
| A13 | 范围 | `git diff` 不得出现 `jaroomaji.*`、`lua/jp_gpt2*`、`lua/sbzr_nova*`、`sync/`、`tencent`、`rimeice.3字`、`rimeice.4字`、`rimeice.5字` |

### 8.2 数量门槛

| 编号 | 检查 | 通过条件 |
| --- | --- | --- |
| B1 | `core-rank` 行数 | 大于 20000 且小于 40000。超出则说明收词范围错了，不要为了卡数去删探针 |
| B2 | `core-rank` 权重 | 每行都在 8000–11999 |
| B3 | `gap-highfreq` 词面数 | 3000–8000，且包含所有未被 `encode_failed` 拒绝的冻结缺失词 |
| B4 | `gap-highfreq` 权重 | 每行都在 6000–7999 |
| B5 | 编码器抽查 | ≥ 48/50 |
| B6 | 同词多码 | 阶段 1 收录的每个词面，开工时存在的码一个都不能少 |
| B7 | 日本专名与成语原文件 | `sbzr.extended.japan.dict.yaml` 与 `chengyu.dict.yaml` 的 SHA256 不变 |

### 8.3 阶段 3 单独记录

阶段 3 不进入 A1–A13 的退出码。在 ACCEPTANCE.md 用 `learning: pass` 或 `learning: fail` 写明四字往返的输入码、上屏词、第二轮前 6 名。`learning: fail` 且没有对应修复时，整个 goal 仍算未完成。

### 8.4 失败时怎么写

不要把阈值改低来获得退出码 0。可以调整的只有：

- 核心层映射公式，前提是仍然单调、仍然落在 8000–11999，并且 A5 的退步保持为 0。
- gap 的 `--min-weight`，前提是新词面数仍在 3000–8000，且冻结缺失词没有被换成另一批。

调整超过两轮仍失败，就停止。提交探针、manifest 和失败报告，在 ACCEPTANCE.md 第一行写 `STATUS: FAIL`，退出码保持 1。不要继续改 Lua、不要打开 `enable_completion`、不要把失败词手写进 `shortcut`。

## 9. 实施顺序

1. 建分支 `lexicon-quality`。不要在 `main` 上改词库。
2. 阶段 0：探针、缺失清单、基线名次、两个原文件 SHA256。先提交这一批测量，再改词库。
3. 阶段 1：生成器、`core-rank`、import、`dicts.js`。跑 A1–A6、A9–A13、B1、B2、B6。通过后再做阶段 2。
4. 阶段 2：编码器抽查通过后才写入 gap 文件。跑 A7、A8、B3–B5、B7，并重跑全部 A 项。
5. 阶段 3：学习往返。
6. `python3 scripts/lexicon_quality_accept.py` 退出码 0，ACCEPTANCE.md 第一行是 `STATUS: PASS`。
7. 自己对照第 8 节表格逐项打勾。有一项没有脚本输出支撑，就不要打勾。

## 10. 明确不做

- 不把词库「做全」。四码空间里，多出来的平权词会把首选弄乱。雾凇作者在 [rime-ice#902](https://github.com/iDvel/rime-ice/issues/902) 里写过：腾讯大词库对整句常常是负的。Mozc 加上 26.7 万词后，日常首选从 87.1% 降到 85.5%。
- 不重写 `base` 或 `sbzr.full` 的第三列。旧计划 `documents/sbzr_wordfreq_optimization_plan.md` 里「不覆盖原表」仍然有效；它关于 `length_priority` 还挂在中文主链上的描述已经过时，以当前 `sbzr.schema.yaml` 为准。
- 不执行 `documents/sbzr_dict_enrichment_plan.md` 里的整库导入。
- 不接青简 `.qjm`，不改 GPT-2 的 0.35 门槛，不为二字词打开神经网络重排。
- 不做「四码 + 首字两笔」。那是另一套手感，本 goal 没有用户授权。
- 不改日语方案，不导入 UniDic、neologd 或 Mozc-UT。日语缺的站名仍按 `documents/sbzr_japanese_living_lexicon_guide.md` 另案追加。

## 11. 提交物

分支 `lexicon-quality` 上至少这些文件：

- `scripts/build_core_rank.py`
- `scripts/lexicon_quality_accept.py`
- `sbzr.chrome.extension/dicts/sbzr.core-rank.dict.yaml`
- `sbzr.chrome.extension/dicts/sbzr.gap-highfreq.dict.yaml`
- `analysis/lexicon-quality/probes.tsv`
- `analysis/lexicon-quality/missing-frozen.tsv`
- `analysis/lexicon-quality/core-rank-manifest.json`
- `analysis/lexicon-quality/gap-manifest.json`
- `analysis/lexicon-quality/ACCEPTANCE.md`
- 对 `sbzr.dict.yaml`、`shared/dicts.js` 的入口修改
- 阶段 3 若需要，对 `documents/sbzr_advanced_usage_guide.md` 的一节

ACCEPTANCE.md 用这个开头：

```text
STATUS: PASS
sandbox: /tmp/sbzr-lexicon-....
librime: <版本或 rime_deployer --version 的原文>
rime-ice: <commit>
core-rank: <sha256> <行数>
gap: <sha256> <词面数>
A1: pass <细节一行>
...
A13: pass
B1: pass
...
learning: pass
```

每一项细节要带数字，例如 `A4: pass 200/200 rime_top3 ext_top3`。失败项写 `fail` 和失败 id 列表，不要只写「大部分通过」。
