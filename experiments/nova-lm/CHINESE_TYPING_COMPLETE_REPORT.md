# 声笔自然中文输入法优化完整报告

> 版本：2026-11-29
> 分支：`dev/sbzr-chinese-blind`
> 最新安全基线：`329b12f`
> 说明：所有实验均在隔离沙箱进行；没有把未验证方案部署到日用 Rime。当前日用配置仍由 `~/chezmoi/dot_local/share/rime` 管理。

## 一、目标

目标是优化声笔自然中文连续输入，使以下场景都能在输入后立即按一次 Space 得到正确结果：

- 短句
- 中等长度句子
- 长句和超长句
- 连续文章

目标验收标准：

1. 独立口语句至少 200 条，首个 Space 提交正确率 ≥95%。
2. 独立文章片段至少 60 段，首个 Space 提交正确率 ≥90%。
3. 逐键 P95 尽量不超过 20ms，并单独观察每句最慢键，防止平均值掩盖卡顿。
4. 保留自定义 SBZR 编码、三码习惯、个人词库、日语切换和跨平台 Rime 结构。
5. 不把测试文章整句硬编码进词库，不用测试目标污染模型或词库。

## 二、实验边界

工作目录：

```text
/home/tetsuya/development/nova-ime/sbzr-blind-audit/source
```

远离日用目录：

```text
/home/tetsuya/chezmoi/dot_local/share/rime
```

日用软链最终核验为：

```text
~/.local/share/fcitx5/rime -> /home/tetsuya/chezmoi/dot_local/share/rime
```

关键验收原则：

- 实际 Space 提交是权威结果，不以候选枚举代替。
- 各轮都关闭用户学习或提交历史，避免前一条测试影响后一条。
- 文章样本使用自动生成码和人工/半人工诊断时，明确标注其局限，不把它伪装成最终发布金标准。
- 日语工作与中文实验分离，未混入中文实验改动。

## 三、测试数据

### 3.1 早期开发集

- 200 条公开口语句。
- 26 段文章片段。
- 另有 60 段旧技术片段、60 段额外片段、180 条旧聊天句，用于交叉诊断。
- 4 条真实用户句：

```text
我今天身体不是很舒服
使用这个打长句
现在打字的效果非常的舒服
我在下班路上
```

### 3.2 冻结独立集

后来重新冻结：

- 200 条未参与调参的公开口语句。
- 60 段新写、不同主题的文章句。
- 文章句每段约 15–19 个汉字。
- 冻结样本文件 SHA-256：

```text
5168c00dbe00f58d4208212c2edbe4dbfea76f9
```

重要限制：文章码串早期曾经错误地把整段文本直接套用 3/4 字 SBZR 缩码公式，导致整段文章被压成 4 键。这种输入没有进入长句组句，属于无效评测，已在报告中明确纠正。后续采用逐词派生和逐字两码对照。

## 四、当前真实效果

### 4.1 真实用户短句

实际立即 Space：

```text
我今天身体不是很舒服        正确
使用这个打长句              正确
现在打字的效果非常的舒服    正确
我在下班路上                正确
```

结果：

- 正确：4/4。
- 最新回归逐键 P95：约 10.19ms。
- 每句最慢键 P95：约 14.13ms。
- 超过 20ms 的键：0/66。

这是目前最可信的日用正向结果。

### 4.2 冻结文章逐词派生

逐词派生、关闭或限制模型的实际 Space 结果长期稳定在：

- 文章：2/60。
- 延迟通常可控制在逐键 P95 约 8–13ms。
- 某次最终基线：2/60，逐键 P95 12.427ms，每句最慢键 P95 45.191ms，最大 62.255ms，超 20ms 键 30/1988。

因此，文章还没有达到 90% 验收标准。

## 五、问题定位过程

### 5.1 不是单纯缺词

曾经把 `sbzr.len2.dict.yaml` 中 63925 条二字词放入隔离常用词层，并用 `rime_deployer --build` 真正重建词库。冻结 260 条实际 Space：

- 口语：112/200。
- 文章：2/60。
- 提交文本与基线逐项一致。

说明简单增加二字词不能解决问题。

### 5.2 不是简单词频不足

尝试：

- 调整 `橘皮、搪瓷、车辙、晾晒、挖开、砖窑、一叠、竹筐` 等低权重词。
- 把权重从约 1000 提到 6000。
- 重新部署隔离词库。

结果：文章仍 2/60，且每句最慢键 P95 上升到约 45ms，最大约 55ms。源表改动已撤回。

已有日常常用词的权重本来就很高，例如：

```text
我们 9998
可以 9656
什么 9456
自己 9314
但是 9204
如果 8972
所以 8862
没有 8772
需要 8695
现在 8571
```

继续盲目提高这些权重会制造同码竞争，不是可靠优化。

### 5.3 不是 Nova 候选数不足

同步 Nova 评分对照：

| 评分候选数 | 口语 | 文章 | 全键 P95 |
|---:|---:|---:|---:|
| 2 | 107/200 | 6/26 | 约 9.6ms |
| 3 | 113/200 | 6/26 | 约 11.6–12.0ms |
| 6 | 118/200 | 6/26 | 约 17.3–17.5ms |

在冻结集上，6 候选约 117/200 口语、2/60 文章；3 候选约 112/200、2/60。Nova 增加预算主要增加延迟，没有解决文章。

### 5.4 不是 beam 太窄

把 beam 从 36 扩到 144、256，并把每段查词提高到 64、每切法提高到 64：

- 260 条提交与 beam36 基线逐项一致。
- 文章仍 2/60。
- 极端宽搜索没有生成更多正确整句。

这证明扩大 beam 不能补充缺失的码边组合。

### 5.5 不是模型等待时间不足

关闭 Nova：

- 口语约 85/200。
- 文章仍 2/60。
- 逐键 P95 约 6.9ms。
- 超 20ms 键为 0。

等待 8ms 后口语约 105–106/200，但文章仍 2/60，且每句最慢键 P95 回到约 37–40ms。模型等待不是文章瓶颈。

### 5.6 不是 Lua filter 的候选顺序

尝试：

- 冻结首次排序。
- 强行把生成候选插到 batch 第一位。
- 按输出长度分层。
- 按首部多样性保留。
- `length_priority.lua` 原生 quality/length filter。

都不能改变 Space 的最终选择。原因是 Rime 的原生 table translator 与 Lua filter 的最终候选选择/质量排序不在同一层。

### 5.7 编码边界和词表一致性问题

例句：

```text
候鸟绕过芦苇荡落在退潮后露出的沙洲上
```

相关词条存在：

```text
候鸟 hbnc
绕过 rkgo
芦苇荡 lwdh / luwzdh
落在 lozl
退潮 tvck
露出 lucu
沙洲 sazb
```

但单字和多字缩码不一致：

```text
芦    lu
苇    wz
芦苇  luwz
芦苇荡 lwdh
```

多字缩码的 `lw` 无法和单字主码 `lu` 在同一连续码流稳定对齐。尝试补 `芦 -> lw` 和批量单字别名后仍为 2/60，延迟变差，全部撤回。

### 5.8 奇数码边确实能恢复候选覆盖

打开实验 `all_codes: true`，允许 1–8 键边界：

- 逐词派生文章正确整句进入候选：60/60。
- 无模型逐键 P95 约 9.5ms。
- 超 20ms 键为 0/1988。
- 但实际 Space 仍 2/60。

这证明：

1. 奇数边/完整码边能恢复候选覆盖。
2. 生成正确候选后，Rime 仍没有把它选为 Space 首选。
3. Nova 在全码宽搜索上会把逐键 P95 推到约 123ms，不能采用。

离线 `exact_k=6` 能把正确句保留到前六，但实际 Space 仍 2/60。

## 六、translator 和 Rime 管线实验

### 6.1 Lua translator 接口

发现 Rime Lua translator 必须使用带 `*` 的注册形式：

```yaml
lua_translator@*exact_translator
```

不带 `*` 会报 `func type error expect function`。带 `*` 后可以生成 translator 候选。

### 6.2 translator 独占 segment

关闭原生 `table_translator@sbzr`，只保留全量 exact translator：

- 单条长句约 350–452ms。
- 60 条文章全量回放超过 180 秒。
- 首选仍有错误。

所以全量 DP 不具备实时性。

### 6.3 受限 translator

固定窄 beam：

```text
beam=12, options=6, per_shape=3
```

结果：

- 文章 0/60。
- 逐键 P95 约 18ms。
- 每句最慢键 P95 约 41ms。

按句长分层：

```text
短句 beam24/options8
中句 beam64/options12
长句 beam128/options16
```

结果：

- 文章 0/60。
- 逐键 P95 71.9ms。
- 每句最慢键 P95 151.2ms。

结论：固定窄 beam 会太早丢正确前缀；分层扩大又造成严重卡顿。

## 七、所有已尝试方向汇总

| 方向 | 结果 |
|---|---|
| 补 63925 条二字词 | 提交逐项不变，文章2/60 |
| 调低权重常用词 | 文章2/60，尾延迟变差 |
| 补单字缩码别名 | 文章2/60，增加歧义 |
| Nova 2/3/6 候选 | 口语有小幅变化，文章无提升 |
| 条件字符模型 | 准确率小幅变化，慢键 P95 约160ms |
| beam 36→256 | 文章无提升 |
| options 6→64 | 文章无提升 |
| wait_ms 增加 | 文章无提升，卡顿增加 |
| 输出长度分层 | 文章无提升 |
| beam 首部/尾部多样性 | 文章无提升 |
| Lua filter 置顶 | Space 不接受 |
| Lua translator 叠加 | 原生 translator 抢候选 |
| translator 独占 | 全量 DP 超时 |
| 受限 translator | 文章0/60 |
| 移除 matcher | 文章2/60，延迟变差 |
| 原生 quality/length filter | 文章2/60 |
| 原生 translator 参数 | 文章2/60 |
| 离线短语 translator | 仍被原生候选覆盖 |

## 八、当前安全基线

当前没有把实验方案部署到日用。安全回归结果：

- 真实用户短句：4/4。
- 最新短句逐键 P95：约10.19ms。
- 每句最慢键 P95：约14.13ms。
- 超20ms键：0/66。
- Python 测试：20 项全部通过。
- Lua 增量测试：通过。
- 精确三码路由：7 项通过。
- 回退测试：通过。
- 工作区：干净。
- 日用软链：仍指向 `~/chezmoi/dot_local/share/rime`。
- 日语实验没有混入中文分支。

## 九、最终结论

当前系统已经得到一个可靠的短句安全基线，但没有达到长文 90% 目标。

当前长文问题不是简单的：

- 缺少常用词；
- 词频太低；
- Nova 不够强；
- beam 不够大；
- Space 等待不够久；
- Lua filter 顺序不对。

真正的结构性问题是：

1. SBZR 混合缩码和单字主码存在边界/编码不一致。
2. 允许完整码边后，候选覆盖可以达到 60/60，但 Rime 原生候选排序不接受 Lua 生成候选作为最终 Space 首选。
3. 全量 DP 可以找到正确路径但不可实时；窄 DP 可实时但会丢路径。
4. 当前安装的 librime 运行时只暴露 C API，没有现成可直接替换的 C++ Translator/Segment 扩展接口。

如果继续追求长文 ≥90%，下一步必须是全新的工程方向：

- 维护 librime 源码级 translator/segment 扩展；
- 或 fork librime，直接修改 Segment/Composition 候选质量合并；
- 或重新设计 SBZR 编码生成规则，使连续码流和单字/多字边界一致；
- 或建立真正独占的、受限的原生 translator，并配套低延迟语言排序。

继续调普通词频、继续添加测试文章词条、继续堆 Lua filter，不会可靠提升长文准确率，也不应部署到日用。

## 十、已推送的重要提交

```text
329b12f  freeze verified safe daily baseline
5761f42  reject native translator parameter tuning
0fe921c  reject single-character code aliases
5b03d8f  locate prose failure in mixed abbreviated codes
e13ab4a  prove odd code edges restore prose coverage
189e358  prototype translator-level exact candidates
39c0c60  reject exclusive exact translator latency
4061a7b  reject fixed narrow translator beam
d0a06ed  reject length-tiered exact translator
9665d33  reject overlay offline phrase translator
8734293  reject native quality length filter
```

这些提交都在中文隔离实验分支，不代表日用配置已经启用。
