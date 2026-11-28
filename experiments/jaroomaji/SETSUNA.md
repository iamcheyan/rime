# 本地假名汉字解码器对照（未部署）

候选后端：[Setsuna IME](https://github.com/esehehelp/setsuna-ime) v0.3.1 (`dc60ffb1b7ed2b2434b1a831b7e37b850eac0289`)。只使用可独立运行的 `setsuna-engine`，不安装其 Fcitx5 或 Windows 输入法前端，不使用联网改写。引擎接收假名、返回整段转换候选；它不依赖 jaroomaji 已经列出正确候选。

| AJIMEE 无前文、不带标点，100 条 | 首选 | 前六 | 耗时 P95 |
| --- | ---: | ---: | ---: |
| Jaroomaji | 6 | 6 | 1.39 ms（逐键，含 Rime） |
| Cymbidium-v1.2-xsmall int8 | 84 | 92 | 12.77 ms（完整读音，纯推理） |
| Diphylleia-v1.0-flash int8 | 86 | 94 | 54.33 ms（完整读音，纯推理） |

Cymbidium 用原标点为 89/100 首选；标点输入不同，不能直接对照第一行。Setsuna 自带 `day` / `long` 套件逐键 harness 对照：89/100、56/60，服务端请求 P95 4.5 ms。该套件来自后端项目，不能算独立发布验收；纯推理和请求耗时也不是接入后的逐键延迟。

复现：先按外部仓库指定 revision 构建 `cargo build --locked --release -p setsuna-engine -p setsuna-bench`；用该 revision 的 `crates/linux/fetch-model.sh --cache-dir <实验目录>` 获取校验过的 int8 权重及 manifest，运行 `setsuna_probe.py <setsuna-engine> <manifest> <evaluation_items.json>`。可传 `--keep-punctuation`。模型与第三方语料不入仓。

下一步先试 Cymbidium：在隔离的 Rime 日语方案保留原罗马字、快捷短语、日语切换和无后端回退；给已经完整解码为假名的输入提供一个本地、有截止时间的候选请求，防止后端阻塞输入。之后用 Rime 逐键重测及独立 200/60 条验收；目前未达到发布条件。
