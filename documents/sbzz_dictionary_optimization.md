# 声笔自整（sbzz）词库迁移与性能优化

## 改动概览

sbzz 由依赖 sbpy 的派生方案调整为独立词库方案。新增 `sbzz.base.dict.yaml` 作为聚合后的基础词典，`sbzz.dict.yaml` 负责导入基础词典及动态同步词表；`sbzz.schema.yaml` 改为直接配置 sbzz 的拼写器、翻译器和过滤器。`default.custom.yaml` 将 sbzz 设为默认方案，`sbzz.custom.yaml` 留作本地补丁入口。

## 词库迁移（agy 汇报）

agy 汇报称，基础词库由 sbzr 原先依赖的 19 个词表聚合去重，剔除重复条目并保留最佳权重，共整理出 920,704 条词条。主词典继续导入 `sbzr.chrome.extension/dicts/sbzr.shortcut`、`sbzr.userdb` 和 `sbzr.userdb.full`，以保留快捷词和用户词频同步入口。

> 注：数量、来源词库覆盖范围和权重去重策略为 agy 的工作汇报，尚未在本次变更中独立复算。

## 性能优化（agy 汇报）

- 移除全量拼写派生规则，改为在基础词库预生成单字三码编码；agy 称生成了 3,666 条此类编码。
- 关闭 completion，设置整句长度上限为 32，采用 table translator 精确查词。
- agy 汇报称，sbzz 的 Prism 索引从约 21 MB 降至 6.1 MB（约减少 71%），并移除导致高 CPU 开销的 Beam Search 与笔画反查逻辑。

## 编译与部署状态

agy 汇报称已完成本地编译，`sbzz.table.bin` 约 18 MB、`sbzz.prism.bin` 约 6.1 MB，并重启 macOS Fcitx5 切换到 sbzz。

当前提交前的复核中，`./rebuild` 在 macOS 上提示需通过 Fcitx5 手动 Redeploy，且未能确认编译产物；之后构建目录中的 sbzz 产物不可用。因此，上述编译体积和运行状态记录为 agy 的报告，不视为本次独立验证结果。验证方式：在 Fcitx5 执行 Redeploy，确认方案列表和输入表现，并检查生成的 `build/sbzz.table.bin` 与 `build/sbzz.prism.bin`。
