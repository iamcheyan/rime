# SudachiDict 动词活用补充表

词干数据源：[SudachiDict](https://github.com/WorksApplications/SudachiDict) `small_lex.csv`（20260428 V1），经过筛选和活用、罗马字转换。授权及保留声明见 [Sudachi-LICENSE-2.0.txt](Sudachi-LICENSE-2.0.txt) 和 [Sudachi-LEGAL](Sudachi-LEGAL)（上游 `830bf9e1313f6f75235ba87ee041e144dbcad8c1`）。只用 small，不导入 core、notcore 或原始压缩包。

```sh
curl -fL https://sudachi.s3.ap-northeast-1.amazonaws.com/sudachidict-raw/v1/20260428/small_lex.zip -o small_lex.zip
python3 generate_sudachi_verbs.py small_lex.zip /tmp/jaroomaji.sudachi_verbs.dict.yaml
```

脚本校验压缩包 SHA-256，按白名单中的写法及原形读音查找现代动词；词性和活用类别必须唯一，且每个所需词干的写法、读音和活用形必须同时在词典中存在，否则整组跳过。生成 `ます・て/で・た/だ・ない` 四种形式。上一批验证词形仍保留；不新增整句，也不修改日语分词或中文方案。部署和使用只需 Rime，不需要安装 Sudachi 或 Python。

隔离逐键回放：66 个动词生成 264 个测试词形，补充前首选 129 个、首屏 145 个；补充后首选 242 个、首屏 264 个，原本正确的 129 个首选未回退。「北へ」「手紙を書きます」「林檎を食べて」仍是首选。含多个助词或助动词的句子仍可能切错；词形测试不是整句准确率。
