# 词库质量：阶段 0 冻结基线

基线提交 `887e3d5bf85aa0320cd6b633cb1534ad59e99887`；雾凇 `927e1cf1d3eeb9bf4be85e3f684dba4dd485b6f6`，只读取 `cn_dicts/base.dict.yaml`。词库、入口和权重尚未更改。以下不是最终验收。

| 探针 | 隔离 librime | 扩展离线排序 |
|---|---:|---:|
| 16 个指定主码首选 | 16/16 | 16/16 |
| 200 个常用二字词首选（也是前 3） | 200/200 | 200/200 |
| 5 个额外码首选（含两个三码） | 5/5 | 5/5 |
| 30 个成语前 30 | 30/30 | 不作验收 |

冻结了 200 条缺词，词面互不重复。`baseline-manifest.json` 记录源码 SHA-256（含快捷词、成语和日本专名原表）、编译码表摘要和 librime/Lua 软件包版本。两次全新沙箱的六份产物逐字节一致。因为固定 216 条在两端原本全是首选，后续 A5 要保持 **216/216**；补词前后不得换样本或放宽标准。

## 复跑

在本 worktree 中，使用与系统 librime 匹配的 `rime_api.h`。生成结果写到新目录，不覆盖已冻结文件。

```bash
ICE=$(mktemp -d /tmp/sbzr-ice-XXXXXX)
git clone --filter=blob:none --no-checkout https://github.com/iDvel/rime-ice.git "$ICE"
git -C "$ICE" update-ref --no-deref HEAD 927e1cf1d3eeb9bf4be85e3f684dba4dd485b6f6
RUN=$(python3 scripts/prepare_lexicon_baseline.py \
  --shared /usr/share/rime-data --rime-include "$RIME_INCLUDE")
python3 scripts/freeze_lexicon_quality.py \
  --sandbox "$RUN/user" --shared /usr/share/rime-data --replay "$RUN/replay" \
  --lua-plugin /usr/lib/x86_64-linux-gnu/rime-plugins/librime-lua.so \
  --ice-clone "$ICE" --output "$RUN/results"
```

沙箱只启用中文 `sbzr` 与其依赖；只在副本中关闭 GPT-2 和用户学习，跳过空的个人词库导入，不读取 `sync/` 或个人历史。扩展排序直接由 Node 执行仓库 `shared/dicts.js` 和 `shared/sbzr-core.js` 的运行时代码，不装载历史词表。没有重新部署或重启正在使用的输入法。
