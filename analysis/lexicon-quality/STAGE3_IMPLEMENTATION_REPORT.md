# Stage 3 实施记录

Stage 3 曾在空沙箱中发现 TableTranslator 对一次性组句候选只记住构成片段，不能在关闭组句后用相同代码复现完整句。此处实现了一个最小的本地用户句子读写组件：`lua/sbzr_learned_sentence.lua`，通过 `rime.lua` 和 `sbzr.schema.yaml` 载入。

用独立、无历史的 Rime 数据目录验证新组件不会在空库时创建用户库；实际 Space 提交后创建 `sbzr_learned_sentence.userdb`，再关闭模型和 `enable_sentence`，同码重输时返回该学习候选。该数据库只存在临时 Stage 3 沙箱，不导出为仓库文件，也不读写 `sync/` 或 `dynamic_freq.local.txt`。

验证结果与可复跑命令见 [学习回归记录](LEARNING.md)、[最终验收报告](ACCEPTANCE.md) 和 `learning.final.json`。