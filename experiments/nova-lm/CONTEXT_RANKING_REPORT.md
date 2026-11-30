# 中文 Nova 上下文重排实验

本实验验证中文 Nova 是否能像日文 Zenzai 一样，使用已确认的前文改变后续候选，而不是把模型效果误认为动态词频。

## 实现

- `lua/sbzr_nova_rank.lua` 在 `commit_notifier` 中维护最近一段已确认中文：最多约 12 个汉字（36 UTF-8 字节）。句末标点、关闭模型、切换方案或约 4 秒无输入会清空。
- `experiments/nova-lm/lua_bridge.cc` 新增 `score_context(candidates, context)`：前文进入模型树，但分数只累计候选部分，避免前文长度直接决定候选排名。
- 中文上下文模式每次最多送 4 个完整编码候选；候选仍必须先由 Rime 词库返回，模型不会生成缺失词条或修改用户词频。
- `experiments/nova-lm/stage.py` 的隔离沙箱对只读大词库使用硬链接，避免重复占用 `/tmp`。

## 可复现验证

依赖固定为 Nova 项目的 `nova-macos` revision `821e6858eb069732f00b9feeb13645af56d3f300`、ggml `ac6f7b44f60fde0091f0b3d99afde48f8c99b13a`、官方 `gpt2.gguf` SHA-256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`。使用与 Debian librime 相容的 Lua 5.2/5.4 ABI 构建原生模块。

隔离回放流程：

```bash
python3 experiments/nova-lm/stage.py "$LAB" \
  --library "$NOVA_SO" --model /path/to/gpt2.gguf
rime_deployer --build "$LAB" /usr/share/rime-data "$LAB/build"
printf 'ta2\nbiye\nhb\nklsi\nziji\nde\nsiye\n' |
  RIME_REPLAY_SPACE_COMMIT=1 "$REPLAY" "$LAB" /usr/share/rime-data sbzr_nova
```

## 结果

两组各独立回放 6 次：

| 已确认前文 | 后续码 | Nova 关闭 | Nova 开启 | 开启命中 |
|---|---|---|---|---:|
| 她毕业后开始自己的 | `siye` | 失业 | **事业** | 6/6 |
| 登上山顶可以开阔 | `siye` | 失业 | **视野** | 6/6 |

这证明前文已经进入中文 Nova 的后续候选评分。它不是动态调频：动态词频改变的是本地学习权重，Nova 改变的是当前候选的上下文排序。

## 延迟

在 Debian 的 i5-1155G7、4 线程、隔离 Rime 回放中，12 句（两组各 6 次）合计 258 个键：

- 逐键 P95：约 36 ms
- 每句最慢键 P95：约 302 ms（首次模型加载和系统调度会拉高）
- 超过 20 ms：约 22/258（约 8.5%，按两组回放统计）
- 空格提交本身 P95：约 0.3 ms

单独的原生 scorer probe 也复现了同一语境效果：`她毕业后开始自己的` → 事业，`登上山顶可以开阔` → 视野；这是模型 API 层的候选评分，不代表每次端到端按键都能在同一延迟内完成。

因此当前版本已经实现上下文选词，但不能宣称“完全没有手感代价”。不同设备、负载、线程和前文长度会改变结果；首次加载可能更慢。默认日用配置仍未部署，图形界面和其他设备尚未验收。
