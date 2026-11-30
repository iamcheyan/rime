# 声笔自然 × Nova：隔离原型（Linux）

使用原声笔自然编码与 Rime 前端。词库和模型可分别打开：`lexicon.py` 从 Nova 采用的万象 v18.1.8 基础词表筛选并重编码；`sbzr_nova_rank.lua` 只在实验 schema 里用官方 Nova v1 GPT‑2 给中文候选打分。长模式先沿已有码表搜索多种切分、增加整句候选，模型不自由补字。长句回归样本位于 `long-cases.tsv` 和 `long-holdout.tsv`，用 `cut -f1` 提取按键串回放。不足四码输入、非中文、少于四字的词、快捷词首选及日语绕过模型。没有模块、模型加载失败或评分无结果时保留原顺序。实验词库使用独立字典与用户库，不污染原版。`Ctrl+Shift+F8` 开关模型，提升的候选标记 `〔Nova〕`；`Ctrl+.` 切日语，`Ctrl+,` 回原版；重新进入实验版需通过 Rime 方案菜单。

## 本机复现

准备仓库之外的空目录 `$LAB`、系统 `rime_deployer`、C/C++17、CMake、Ninja、Python ≥ 3.11、librime 与其 Lua 的开发头文件。本机为 librime 1.16.1 + Lua 5.2；下面的 Lua 库必须与 librime 实际链接的 Lua ABI 一致。命令在本目录运行。

```bash
curl -fL https://github.com/nova-ime/nova-model/releases/download/v1/gpt2.gguf -o "$LAB/gpt2.gguf"
curl -fL https://github.com/amzxyz/rime-wanxiang/releases/download/v18.1.8/rime-wanxiang-zrm-fuzhu.zip -o "$LAB/wanxiang.zip"
printf '%s  %s\n' b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3 "$LAB/gpt2.gguf" | sha256sum -c -
git clone https://github.com/nova-ime/nova-macos "$LAB/nova"
git -C "$LAB/nova" checkout --detach 821e6858eb069732f00b9feeb13645af56d3f300
git clone --depth 1 --branch v0.11.0 https://github.com/ggml-org/ggml "$LAB/ggml"
test "$(git -C "$LAB/ggml" rev-parse HEAD)" = ac6f7b44f60fde0091f0b3d99afde48f8c99b13a
cmake -S "$LAB/ggml" -B "$LAB/ggml-build" -G Ninja -DGGML_BUILD_TESTS=OFF -DGGML_BUILD_EXAMPLES=OFF -DGGML_OPENMP=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build "$LAB/ggml-build"
g="$LAB/ggml-build/src"
c++ -std=c++17 -O3 -fPIC -shared -I"$LAB/nova/nova-lm" -I"$LAB/ggml/include" -I"$LUA_INCLUDE" lua_bridge.cc -L"$g" -Wl,-rpath,"$g" -lggml -lggml-base "$LUA_LIB" -o "$LAB/sbzr_nova_native.so"
cc -Wall -Wextra -I"$RIME_INCLUDE" replay.c "$RIME_LIB" -Wl,-rpath,"$(dirname "$RIME_LIB")" -o "$LAB/replay"
python3 lexicon.py "$LAB/wanxiang.zip" "$LAB/extra.yaml"
python3 stage.py "$LAB/combined" --dictionary "$LAB/extra.yaml" --library "$LAB/sbzr_nova_native.so" --model "$LAB/gpt2.gguf"
rime_deployer --build "$LAB/combined" "$RIME_SHARED" "$LAB/combined/build"
printf 'srfa\n@jp\n' | "$LAB/replay" "$LAB/combined" "$RIME_SHARED" sbzr_nova
bash smoke.sh "$LAB/smoke" "$LAB/replay" "$RIME_SHARED" "$LAB/sbzr_nova_native.so" "$LAB/gpt2.gguf"
```

`stage.py` 不传可选参数是基线，只传词库是补词对照。`replay` 每行接受一串 ASCII 按键，输出按键串、该串最慢单键毫秒数、最多 30 个候选；`@jp` 检查快捷切换并回到原版（请放在最后）。环境变量 `LUA_LIB` / `RIME_LIB` 为实际共享库路径，`LUA_INCLUDE` / `RIME_INCLUDE` 为相应头文件目录；NixOS 上 `RIME_SHARED=/run/current-system/sw/share/rime-data`。

## 结果与限制

- 后续已部署独立 `sbzr_nova` 方案；操作与真实同码 A/B 案例见 `documents/sbzr_nova_trial.md`。支持四码四字词重排；平均每字概率优势至少 0.35 才提升。`jbds` 的真实 A/B 回放约 18–22 ms，关闭后约 0.1 ms，不能作为延迟分布。
- 500 条实验词中 387 条与已有静态码表全码冲突。按上游排序抽前 50 条回放，原版 0 条进首屏，补词版 50 条进首屏，其中 10 条成了首选。刻意抽的是新增词，不能当日常准确率；没有用日用词频。这是初版未开启四码重排的对照；后续开放四码四字词后，同码首选可发生变化。
- 在隔离夹具里让「我碍合税」和「我爱喝水」共用测试码 `zzzzzzzz`，前者原本第一；启用真实模型后，后者第一，最慢单键实测约 13 ms。夹具只验证 Rime → 模型 → Rime 的通路，不代表真实长句准确率或延迟分布。
- 原版、补词及补词+模型都通过日语往返检查。没替换日用配置，也没测试 Fcitx5 图形界面。
- 模型不会补回排序前不存在的整句；实验版还没有跨上屏上下文、完整解码或异步推理。词表用现有主音派生规则，不能保证所有多音字在词中的实际读音；导入前应继续做同码和普通语句回放。

Nova `tree_lm.h` 与模型由 Nova 项目提供（GPL-3.0）；权重和源码依赖不入仓。转换的词表注明万象来源（CC BY 4.0）。

## 全拼回归测试

`lua5.1 experiments/nova-lm/test_pinyin_router.lua` 在仓库根目录运行，不需要 Rime 或模型文件。它验证：奇数长度的全拼码会进入重排、全拼路径不调用双拼组句器、双拼仍拒绝奇数码。
