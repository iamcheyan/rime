# 日语盲打验收

保留 Rime 内日语和现有键位。发布门槛：至少 200 条未用于调参的日常短句首选 ≥95%，至少 60 段未用于调参的长文首选 ≥90%，本机逐键 P95 ≤20 ms，原有日语快捷键和中文方案无回退；最后验证桌面部署再推送。百分比按条计，每个预先记录的合理写法都可接受。最终样本在冻结候选方案前不用于调参。不要以用于调试的旧文学选段冒充盲测。

## 公共压力测试（不是发布验收集）

[AJIMEE-Bench](https://github.com/azooKey/AJIMEE-Bench) `401666cd56d1a570c2021798b64b6da4396bfd45` 的 JWTD_v2/v1：用无左文 100 条，去掉输入和目标标点，转换为罗马字后逐键回放。修改后的输入使这组分数不能和上游原始协议直接比较。测试数据不在本仓库；上游数据授权 CC BY-SA 3.0。用 `ajimee.py` 和当前 `../nova-lm/replay.c` 构建的回放器：

```sh
python3 ajimee.py /path/to/replay /path/to/isolated-rime /path/to/shared-rime /path/to/new-report.json \
  --dataset /path/to/AJIMEE-Bench/JWTD_v2/v1/evaluation_items.json
```

当前字典基线：100 条全部回放，5299 键。首选/首屏/前30分别命中 6/6/6，逐键 P95 1.39 ms。现有 42 个日常句、56 个活用、6 项简码同音词检查继续通过。这表明下一步应扩大整段候选覆盖，而非只做候选重排。应在同一协议下对照专业假名汉字解码器，再评估是否可作为 Rime 内的可选后端；保持 Windows/Linux 部署与回退机制。未达到发布门槛前不换用日用方案。最终验收用 `--release daily.tsv long.tsv` 替换 `--dataset`；两列分别为连打罗马字和可接受结果（`|` 分隔）。准确率或延迟未过会返回退出码 2；快捷键和中文回归另测。
