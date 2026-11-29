# 声笔自整集成验收（Debian）

**四方案集成与 `sbzr` 回归通过。Nova 开启后的长句质量和延迟仍不宜作为默认配置。** 验证源码为 `ffe569c`，对照 `d64ef0d`。没有改日用目录、重启输入法或合入 `main`。

- 全新沙箱安装并编译 `sbzr`、`sbzz`、`easy_en`、`jaroomaji`，无配置资源加载错误。四方案实际空格提交分别得到「我们」「我们」「hello」「日本」。安装器 9 个测试通过；在同一 librime 会话里切换四方案并回到 `sbzr` 后，上屏仍正确。
- `sbzz.base` 覆盖原 `sbzr` 静态表的全部 917,038 组词码，另有 3,666 组单字三码；统计不涉个人库。两方案继续各用自己的运行时用户库；`sbzz` 全量配置里显式导入的快捷词和同步词表先于基础表，合成样例确认同词同码时保留覆盖权重。`sbzr` 使用上游与集成版过滤器分别测 270 条：前 30 候选及即时空格上屏均逐条一致。测试前隔离了会自行生成的 Lua 学习库，防止前一轮污染后一轮。
- Nova 可在 `sbzz` 用 `Ctrl+Shift+F8` 独立开关，默认关闭；它与 `sbzr` 复用同一份权重。沙箱插桩记录 `sbzz` 的历史回归输入确实返回 6 批有效分数，而不是仅检查开关。权重和原生库版本见 [BASELINE.md](BASELINE.md)。
- 普通输入固顶候选改为流式输出。245 条回放空格提交及前 6 顺序不变，逐键 P95 从 448–514 ms 降到 1.28–1.38 ms，峰值 RSS 从约 85–86 MiB 降到约 60–61 MiB。两条前 30 仅少了末尾原码回显。

## 54 条公开文章片段

两轮空格提交逐条一致。候选枚举独立运行；不能用候选命中代替空格命中。逐条见 [article-results.tsv](article-results.tsv)，两轮性能见 [article-metrics.json](article-metrics.json)。

| 指标 | Nova 关 | Nova 开 |
|---|---:|---:|
| 诊断集即时空格 | 10/36 | 15/36 |
| 对照集即时空格 | 2/18 | 4/18 |
| 诊断集前 6 / 前 30 | 10/36 / 10/36 | 15/36 / 15/36 |
| 对照集前 6 / 前 30 | 2/18 / 2/18 | 6/18 / 6/18 |
| 逐键 P95 | 0.618–0.643 ms | 36.042–37.639 ms |
| 每条最慢键 P95 | 0.902–0.904 ms | 84.509–99.680 ms |
| 空格 P95 | 0.371–0.392 ms | 1.422–1.515 ms |
| 单键超过 20 ms | 0/786 | 180–182/786 |
| 峰值 RSS | 60.5–60.6 MiB | 214.4–214.5 MiB |

只调整 `sbzz` 两个已有词条的权重：`心里/xnli` 8000→8100、`见着/jmze` 1103→3000。单独打这两个编码时，首选从「心理」「见责」切到「心里」「见着」。与相同解码器下的未调频版本对比，诊断集开、关模型各新增 1 条正确上屏，对照集逐条不变；没把文章句子塞进词库。固定 54 条里，Nova 开相较关多打对 7 条，没有由对变错；「买一碗酒」和「那就能买一样荤菜」在候选轮排第 2，实际空格却没打对。

## Nova 原生库内存复测

新版原生库不再为共享布局的输入嵌入和输出投影各存一份相同权重；有独立输出权重或需要重排布局时，仍使用原来的路径。Debian x86-64 上用同一 GGUF、同一回放交错重测两轮，峰值 RSS 从 219,172–219,372 KiB 降到 202,352–202,600 KiB（节省约 16 MiB）。108 个原生分数逐值相同，54 条文章的提交与目标候选名次完全相同；新库下 270 条 `sbzr` 上游与集成版回归仍通过。没有证据表明这一调整能提速。

新版全套复跑：Nova 开启时逐键 P95 为 39.516–40.360 ms、峰值 RSS 为 202,628–203,016 KiB；关闭时逐键 P95 为 0.619–0.686 ms、峰值 RSS 为 61,904–62,436 KiB。见 [native-memory-metrics.json](native-memory-metrics.json)。新版库 SHA-256 为 `d69fba1df80d3886c8c3c4c9441cc784bd4a6753439f079262b80f19e1da377e`。用 `lua5.4 experiments/nova-lm/test_tied_weights.lua BEFORE.so AFTER.so gpt2.gguf` 可单独复核分数一致性。

## 暂未采用的提速策略

限时评分的完整对照表见 [BOUNDED-NOVA-EXPERIMENTS.md](BOUNDED-NOVA-EXPERIMENTS.md)；按输入长度延后 Nova 的实验见 [NOVA-ACTIVATION-THRESHOLDS.md](NOVA-ACTIVATION-THRESHOLDS.md)；非阻塞预取的结果见 [ASYNC-PREFETCH-EXPERIMENT.md](ASYNC-PREFETCH-EXPERIMENT.md)；Linux `float` 点积累加实验见 [FLOAT-LOGP-EXPERIMENT.md](FLOAT-LOGP-EXPERIMENT.md)；按编码长度选择 Nova 的实验见 [LENGTH-RANGE-EXPERIMENT.md](LENGTH-RANGE-EXPERIMENT.md)；SBZZ 默认线程数实验见 [SBZZ-THREADS-EXPERIMENT.md](SBZZ-THREADS-EXPERIMENT.md)。

仅在诊断集筛选：12 ms 限时评分把逐键 P95 降到约 11 ms，但命中由 14/36 降回 9/36；将送评上限减到 8 或每种切分只送 1 条，更新版的命中由 15/36 降为 13/36。原生模型前缀复用和 OpenMP 在两次交错回放中没有稳定提速。将组句搜索宽度从 36 减到 18 时，54 条即时提交不变，但 26 条前 30 列表改变，延迟改善也未稳定超过轮次波动，因此未采用。保留不改结果的 Lua 组句前缀复用，未把上面任何牺牲准确率的档位设为默认。该测试是文学片段的全段盲打，不代表日常短词输入，更不是 Mac Fcitx5 手感验收。

## 最后一轮隔离复测

加入快捷词与同步词表优先级检查后，全套脚本再次通过。两轮模型开启的逐键 P95 为 35.647 / 37.207 ms（仍未达到 20 ms），峰值 RSS 为 202,556 / 202,648 KiB。两轮模型关闭为 0.685 / 0.618 ms，均无键超过 20 ms。54 条文章上屏和目标候选名次与前一版逐条相同。见 [final-replay-metrics.json](final-replay-metrics.json)。

## 复跑

在仓库根目录运行（需 Debian librime 1.13.1 API 头文件、系统 Lua 插件、已验证 Nova 原生库和 GGUF，以及 Python PyYAML）：

```sh
python3 -B experiments/nova-lm/sbzz_accept.py \
  --include /path/to/librime/include \
  --lua-plugin /usr/lib/x86_64-linux-gnu/rime-plugins/librime-lua.so \
  --nova-runtime /path/to/sbzr-nova-local
```

脚本新建沙箱、禁用学习并记录模型分数和逐键/空格性能；不读取或部署日用 Rime 配置。`PASS` 表示功能、模型调用、可重复性及回归检查通过，不是给模型开启时的速度或整句准确率判定达标。
