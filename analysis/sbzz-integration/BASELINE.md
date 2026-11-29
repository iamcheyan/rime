# 声笔自整：集成与文章回放基线

- 上游：`d64ef0d`。由 `sbzr.dict.yaml` 列出的非用户表（含 `sbzr.full`）有 917,038 个不同词码，原有 `sbzz.base` 全部覆盖，另有 3,666 组单字三码。快捷词与显式导入的同步词表不在此统计中；没有读取日用用户库。
- 环境：Debian x86-64、Intel i5-1155G7、librime 1.13.1、librime-lua `1.13.1+dfsg1~git20241221-1`。隔离安装四方案，无用户学习。`sbzz.table.bin` 为 19,097,428 字节、`sbzz.prism.bin` 为 6,436,156 字节。
- Nova：共享 `sbzr-nova-local`，模型 SHA-256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`；原生库 SHA-256 `aa2c9ac9b2b0579113288eda5f7921a2cb52280da5761d92367d471f950703bd`。隔离插桩验证模型能实际返回分数：历史回归 `niglwjzijicesiyixw` 获得 4 个分数；关闭模型没有调用。对 `sbzr` 以改前/改后 Lua 单独回放 5 个探针，全候选列表一致。

## 固顶候选性能（Nova 关）

冻结的 [245 条按键](fixed-ab-keys.txt) 包括从 `sbzz.fixed.txt` 按固定种子 1927 抽出的 240 个纯小写 1–3 键编码及 5 个回归。每组两次独立进程，交错执行；每轮 719 键。只有 `lua/sbxlm/fix.lua` 不同，旧版取 `f5c4a89`。毫秒数为最近秩 P95；RSS 为 `wait4` 的进程峰值。

| 指标 | 旧版（两轮） | 流式候选（两轮） |
|---|---:|---:|
| 逐键 P95 | 447.739 / 514.437 | 1.382 / 1.276 |
| 每条最慢键 P95 | 739.628 / 823.486 | 3.901 / 3.388 |
| 空格 P95 | 11.526 / 12.769 | 0.645 / 0.650 |
| 超过 20 ms | 231 / 232 | 3 / 3 |
| 峰值 RSS（KiB） | 88,172 / 86,960 | 62,036 / 61,876 |

245/245 空格提交及前六候选不变；243/245 前 30 列表完全一致，另两条 `ghe`、`cia` 仅少了末尾原码回显。这组数字不是开模型时的性能，也不代表 Mac Fcitx5。

## 公开文章：词频调整前基线

维基文库：[《背影》](https://zh.wikisource.org/w/index.php?oldid=2570094)、[《荷塘月色》](https://zh.wikisource.org/w/index.php?oldid=2570152)用于诊断；[《孔乙己》](https://zh.wikisource.org/w/index.php?oldid=2605389)用于对照，只看汇总、不用它选词或参数。固定修订、OpenCC `t2s.json`、pypinyin 0.55.0，按章节原顺序各取 18 个不同的 4–12 字片段，每个字用双拼全码。旧版异体字与自动注音可能不等同于真实择码，因此这是全段按键的精确复现率，不是人工打字正确率。上屏回放不预查候选、不等待。

[冻结样本](article-cases.tsv) SHA-256 `e37cafd95d063ff84dcac04f3915e77999c46efbc28993534bf28efd6b44fa5a`；[逐条输出](article-baseline.tsv)。

| Nova | 诊断集空格精确匹配 | 对照集空格精确匹配 | 逐键 P95 | 每条最慢键 P95 | 空格 P95 | 键 >20 ms |
|---|---:|---:|---:|---:|---:|---:|
| 关 | 9/36 | 2/18 | 5.416 ms | 14.024 ms | 4.554 ms | 2/786 |
| 同步模型 | 14/36 | 4/18 | 41.453 ms | 84.875 ms | 1.745 ms | 194/786 |

这轮证实 Nova 能改善部分组句，但同步模式还有明显卡顿；关闭时诊断集精确答案在前 30 内只有 9/36，不能指望只重排就解决其余错误。未将文章片段入库。

## 复跑

用 `scripts/install-rime.py --language all --skip-model --no-deploy --rime-dir "$USER_DIR"` 安装到新建临时目录；英文与 `sbzz` 的翻译器均在沙箱中关闭用户库。用 `rime_deployer --build "$USER_DIR" /usr/share/rime-data "$USER_DIR/build"` 编译。若测模型开启，从已经验证过的安装复制 `sbzr-nova-local` 到该临时目录。用对应 librime 头文件编译 `cc -O2 experiments/nova-lm/replay.c -lrime -o "$REPLAY"`。运行时指定临时 `HOME`、`XDG_*` 和 `TMPDIR`，Debian 上通过 `LD_PRELOAD` 加载系统 `librime-lua.so`：

```sh
# 不访问实际输入法目录；USER_DIR、REPLAY 为上一步沙箱绝对路径。
export RIME_REPLAY_SPACE_COMMIT=1 RIME_REPLAY_KEY_TIMES=1
# 模型关；模型开启则先向回放输入单独送一行 @toggle，并验证输出是 1。
tail -n +2 analysis/sbzz-integration/article-cases.tsv | cut -f4 |
  "$REPLAY" "$USER_DIR" /usr/share/rime-data sbzz
# 枚举候选，须使用另一次独立回放并取消 RIME_REPLAY_SPACE_COMMIT。
```

样本生成器：`uv run --no-project --with pypinyin==0.55.0 --with beautifulsoup4==4.13.4 python experiments/nova-lm/sbzz_article_cases.py HTML_DIR`，HTML 文件名依次为 `beiying.html`、`hetang.html`、`kongyiji.html`。
