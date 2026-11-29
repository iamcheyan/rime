# 原生 Rime Nova Filter 端口检查

为了真正解决 Nova 的同步按键延迟，下一步候选方向是把上游 `nova_lm_filter` 从 Lua filter 迁到 librime 原生 Filter：原生 Filter 可以在 `Apply()` 中取前若干句，并在 commit notifier 中预热下一次上下文。

本轮先做了只读编译可行性检查，没有改系统包或源码。Debian 本机虽然有 librime 1.13.1 runtime 和 API 头文件，但缺少 `boost/signals2/connection.hpp`（`libboost-dev` 未安装），因此上游 `NovaLmFilter` 无法在当前环境直接编译。上游 filter 还依赖 Rime C++ Registry、Engine、Context、Translation 和 CandidateList，不是现有 Lua bridge 的小改动。

结论：原生 Filter 是当前最可能同时解决“异步预热 + 候选刷新”问题的方向，但需要先引入/提供匹配版本的 Boost 和 librime C++ 开发头/库，并做独立插件沙箱；本轮不擅自安装系统依赖、不触碰日用输入法目录，也不把未编译的 native filter 接入默认 schema。
