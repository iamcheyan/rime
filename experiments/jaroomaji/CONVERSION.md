# 日语连打回归（不使用模型）

- 在已核对的 `ます` 形和 `て／で` 形上组合有限的常用后缀，生成 `ました／ません／ませんでした／ましょう／ますか` 和 `～ておく／～てみる／～ている／～てください` 的部分常用形。生成表共 900 条，不依赖 Python 运行时。
- 用一张小词表补常见助词搭配（如 `学校に`、`本を`、`明日には`）。日语快捷词只在完整输入等于所登记的简码时展开，避免 `atodekakuninshimasu` 被拼成「後で確認しますします」。原样输入 `kakunin` 等简码仍可用；不再把拼写派生规则应用于快捷词，如需别名请在快捷词表显式登记。

复现（在隔离目录编译 `jaroomaji`，回放器构建参见 `../nova-lm/README.md`）：

```sh
python3 generate_polite_forms.py /tmp/jaroomaji.polite_forms.dict.yaml
python3 check_sentences.py "$LAB/replay" "$LAB/rime" "$RIME_SHARED"
```

验收：30 条开发句加 12 条扩展句，首选从 8/42 到 42/42；扩展句在实现途中用于补查，不能当作独立盲测。另检查了 56 个活用形进首屏、6 项简码/同音词首选（包括 `okimasu` 仍首选「置きます」）。以上 104 项也在正在运行的 Fcitx5 候选面板逐键回放通过。测试覆盖常用表达，不表示任意同音句都能准确转换。Windows 需使用带 librime-lua 的 Rime（小狼毫）重新部署；本轮在 Linux 验证。
