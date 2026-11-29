# Stage 3：隔离的用户句子学习回归

Stage 3 复用了一个当前所有静态词表都没有的四字句子：`春天西瓜`，声笔自然键 `cptmxigw`。Kuromoji/词库检查确认它不在导入的 Rime 字典表中。模型开启时 Lua 组句器可以从静态词边生成这个候选；这只是上屏前的合成结果，不是静态词库命中。

## 发现与修复

初次检查发现：`translator/enable_user_dict: true`、`enable_encoder: true` 和 `encode_commit_history: true` 虽然在方案文件里，但一次性 Lua `nova_sentence` 候选经 Space 提交后，Rime TableTranslator 只记录了组成片段，未保存完整 `输入码 → 句子` 映射。因此禁用 GPT‑2/表内组句后，重新输入同一代码无法复现该句。

补入 `lua/sbzr_learned_sentence.lua`，并在 `rime.lua` 和 `sbzr.schema.yaml` 接入一个专用的本地读写器：

- 提交通知以当前完整代码为 key，把已提交的 4–32 汉字句保存到 Rime 用户数据目录下的 `sbzr_learned_sentence.userdb`。
- 后续相同代码时，若该库已经存在，则将学习到的句子作为首选候选。
- 空白沙箱只读检查时不会创建数据库；只有真正的合成提交才初始化它。
- 不使用或导出 `sync/`、`dynamic_freq.local.txt`、个人历史或现有 LevelDB；句子测试只写到独立临时沙箱。

Stage 3 在真实 librime API 上依次输入代码、选择并空格提交生成的候选；之后在临时副本重新编译，关闭 GPT‑2 和 `enable_sentence`，再以同一个代码回放。这样第二轮的候选来自持久学习库，不会由原组句器重新生成。

## 复跑

```bash
python3 -B scripts/test_lexicon_learning_stage3.py \
  --stage1-acceptance /tmp/<stage-2-acceptance>/acceptance.json \
  --shared /usr/share/rime-data \
  --rime-include <matching-librime-include-dir> \
  --lua-plugin /usr/lib/x86_64-linux-gnu/rime-plugins/librime-lua.so \
  --tmp-root /dev/shm \
  --output analysis/lexicon-quality/learning.final.json
```

`learning.final.json` 与 `learning.final.stdout.txt` 是这次通过的逐项结果和原始输出。确认 `static_target_hits` 为空、真实 Space commit 为 `春天西瓜`、出现合成用户库、改版临时重建成功且第二轮 `rank_after <= 6`。
