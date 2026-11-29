STATUS: PASS
sandbox: /tmp/sbzr-lexicon-baseline-5cv4w8q9/user
librime: 1.13.1 (Debian librime1t64 1.13.1+dfsg1-1; Lua plugin ABI 504 / Lua 5.4.7)
rime-ice: 927e1cf1d3eeb9bf4be85e3f684dba4dd485b6f6
core-rank: 544e612791e20d788c5152cdb68e103d8b328b65f1c51ab1ed2c68a641db6088 30823 rows
gap: 05b3abfbc1bd05eeb52af81ae73b5bf828af273828ccce6e70faf9e746d11b 3003 surfaces / 3007 rows

第 0 阶段基线已在 `efa83df` 冻结提交。16 个主码和固定 200 词样本在改动前，Rime 与扩展均为首选；30/30 成语均在 Rime 前 30。源文件和探针详见 [BASELINE.md](BASELINE.md) 与 `probes.tsv`。

第 1 阶段核心层有 30,823 行、23,669 个词面，全部权重 8000–11999。映射严格单调。200 点间隔仅应用于同一码上的不同原权重竞争项；权重区间最多容纳 20 个全局分隔层，因此其余无法分开的词对（清单记录在 core manifest）按单调映射排序。Stage 1 全门槛通过。

第 2 阶段只使用固定 Rime-Ice base；阈值 6720，加入 3,003 个新词面、3,007 组词码，权重 6000–7999。50 项固定编码交叉抽查 50/50。

learning: pass — 阶段 3 在静态词库不存在的合成句 `春天西瓜`（`cptmxigw`）上，真实 Space commit 正确，生成隔离 `sbzr_learned_sentence.userdb`；第二轮临时副本关闭 GPT‑2 与表内组句后，用户学习候选在 top 6 中排名 #1。详见 [learning.final.json](learning.final.json)、[LEARNING.md](LEARNING.md) 和 `documents/sbzr_advanced_usage_guide.md` §2.4。学习库仅位于 `/dev/shm` 临时沙箱，不触碰或导出个人资料。

范围审计通过：无 `sync/`、个人 userdb、`dynamic_freq.local.txt` 或真实上屏日志读取/修改；无 Jaroomaji、GPT-2/Nova 排序、模型、键位、腾讯词库或 Rime Ice 3 字及更长词表改动。`main` 未合并/推送；日用配置及运行输入法未重启或部署。`A13` 对全部修改路径为 0 禁止项。

验证：阶段 2 验收脚本进程退出码 **0**；stage-3 真实 Rime API 学习往返退出码 **0**；验收脚本 7 个单测通过；冻结输入 SHA256 校验通过；Lua 语法和 `git diff --check` 通过。扩展排序用实际 `shared/sbzr-core.js` max-weight 实现，无浏览器 UI 改动。

## 阶段 2 验收脚本原始 stdout

```
STATUS: PASS
stage: 2
sandbox: /tmp/sbzr-lexicon-baseline-5cv4w8q9/user
librime: 1.13.1
rime-ice: 927e1cf1d3eeb9bf4be85e3f684dba4dd485b6f6
core-rank: 544e612791e20d788c5152cdb68e103d8b328b65f1c51ab1ed2c68a641db6088 30823
gap: 05b3abfbc1bd05eeb52af81ae73b5bf828af273828ebccce6e70faf9e746d11b 3003
snapshot: /tmp/sbzr-lexicon-accept-owo78q62/acceptance.json
A1: PASS 16/16 Rime primary #1 or exempt_shortcut: []; failures=[]
A2: PASS 16/16 extension primary #1; failures=[]
A3: PASS 3/3 four-key variants #1 in both engines; failures=[]
A4: PASS 200/200 top 3 in both engines, with eligible first choice; failures=[]
A5: PASS 432/432 engine-specific baseline #1 retained; failures=[]
A6: PASS 30/30 idioms Rime top 30; failures=[]
A7: PASS 200/200 Rime top 30; required=140; misses=[]
A8: PASS 442/442 stage-1 ranks not regressed in either engine; failures=[]
A9: PASS 421/421 effective layer; placement=True; failures=[]
A10: PASS deployer exit=0; sbzr.table.bin=19052380 bytes
A11: PASS 10/10 Rime #1; SHA256 unchanged=True; rule=first ten distinct words in pinned file order; exact four lowercase keys, 24000–25000, no other shortcut surface on the same code; no filtering by measured rank; selected=['H01:天下无敌/txwd rime=1', 'H02:Neovim/nvim rime=1', 'H03:人工智能/rgzn rime=1', 'H04:周六日/zlri rime=1', 'H05:差分逻辑/cflj rime=1', 'H06:苦行僧/kxsg rime=1', 'H07:跑通/pkts rime=1', 'H08:源表/yrbc rime=1', 'H09:sshd/sshd rime=1', 'H10:sftp/sftp rime=1']; conflicts={'api': {'API': 2, 'api': 1}, 'aws': {'AWS': 2, 'aws': 1}, 'azure': {'Azure': 2, 'azure': 1}, 'chatgpt': {'ChatGPT': 2, 'chatgpt': 1}, 'claude': {'Claude': 2, 'claude': 1}, 'cli': {'CLI': 6, 'cli': 1}, 'cloudflare': {'Cloudflare': 2, 'cloudflare': 1}, 'css': {'CSS': 2, 'css': 1}, 'deepseek': {'DeepSeek': 2, 'deepseek': 1}, 'dns': {'DNS': 2, 'dns': 1}, 'docker': {'Docker': 2, 'docker': 1}, 'dockerfile': {'Dockerfile': 2, 'dockerfile': 1}, 'ec2': {'EC2': 'not_queried', 'ec2': 'not_queried'}, 'ecs': {'ECS': 2, 'ecs': 1}, 'eks': {'EKS': 2, 'eks': 1}, 'gcp': {'GCP': 2, 'gcp': 1}, 'gemini': {'Gemini': 2, 'gemini': 1}, 'git': {'Git': 2, 'git': 1}, 'github': {'GitHub': 2, 'github': 1}, 'gitlab': {'GitLab': 2, 'gitlab': 1}, 'go': {'Go': 8, 'go': 7}, 'graphql': {'GraphQL': 2, 'graphql': 1}, 'grpc': {'gRPC': 2, 'grpc': 1}, 'html': {'HTML': 2, 'html': 1}, 'http': {'HTTP': 2, 'http': 1}, 'https': {'HTTPS': 2, 'https': 1}, 'iam': {'IAM': 2, 'iam': 1}, 'javascript': {'JavaScript': 2, 'javascript': 1}, 'json': {'JSON': 2, 'json': 1}, 'jwt': {'JWT': 2, 'jwt': 1}, 'kubernetes': {'Kubernetes': 2, 'kubernetes': 1}, 'lambda': {'Lambda': 2, 'lambda': 1}, 'linux': {'Linux': 2, 'linux': 1}, 'llama': {'Llama': 2, 'llama': 1}, 'macos': {'macOS': 2, 'macos': 1}, 'mcp': {'MCP': 2, 'mcp': 1}, 'nixos': {'NixOS': 2, 'nixos': 1}, 'node': {'Node': 2, 'node': 1}, 'nodejs': {'Nodejs': 2, 'nodejs': 1}, 'oauth': {'OAuth': 2, 'oauth': 1}, 'openai': {'OpenAI': 2, 'openai': 1}, 'python': {'Python': 2, 'python': 1}, 'rag': {'RAG': 2, 'rag': 1}, 'rest': {'REST': 2, 'rest': 1}, 'rust': {'Rust': 2, 'rust': 1}, 's3': {'S3': 'not_queried', 's3': 'not_queried'}, 'sdk': {'SDK': 2, 'sdk': 1}, 'sql': {'SQL': 2, 'sql': 1}, 'ssh': {'SSH': 3, 'ssh': 1}, 'ssl': {'SSL': 2, 'ssl': 1}, 'tcp': {'TCP': 2, 'tcp': 1}, 'tls': {'TLS': 2, 'tls': 1}, 'toml': {'TOML': 2, 'toml': 1}, 'typescript': {'TypeScript': 2, 'typescript': 1}, 'udp': {'UDP': 2, 'udp': 1}, 'uuid': {'UUID': 2, 'uuid': 1}, 'vpc': {'VPC': 2, 'vpc': 1}, 'wasm': {'WASM': 2, 'wasm': 1}, 'windows': {'Windows': 2, 'windows': 1}, 'yaml': {'YAML': 2, 'yaml': 1}}; failures=[]
A12: PASS 0 history paths after replay: []
A13: PASS 0 forbidden changed paths: []
B1: PASS 30823 rows; require 20000 < rows < 40000
B2: PASS 30823 rows; invalid=[]
B3: PASS 3003 surfaces; frozen misses=[]
B4: PASS 3007 rows; invalid=[]
B5: PASS 50/50; stride=6054; mismatches=[]
B6: PASS 30823/30823 pinned public word/code pairs retained across 23669 core surfaces; misses=[]
B7: PASS 2/2 original tables unchanged: []
```

## 阶段 3 学习测试原始 stdout

```
{
  "timestamp": "2026-11-29T10:05:13.207931+00:00",
  "test_phrase": "春天西瓜",
  "test_code": "cptmxigw",
  "stage": "phase7_verdict",
  "result": "PASS",
  "details": {
    "sandbox_created": true,
    "static_dictionary_files_checked": 20,
    "static_target_hits": [],
    "stage3_snapshot_stage": 2,
    "initial_input_rc": 0,
    "candidates_before_commit": [
      "春天西瓜",
      "cptmxigw",
      "春天",
      "村田",
      "春头",
      "春条"
    ],
    "commit_rc": 0,
    "committed_text": "春天西瓜",
    "synthetic_user_databases": [
      "sbzr_learned_sentence.userdb"
    ],
    "synthetic_learned_store": "sbzr_learned_sentence.userdb",
    "learning_deploy_exit": 0,
    "learning_deploy_log": "/dev/shm/sbzr-learning-dc8nkieo/learning-redeploy.log",
    "requery_rc": 0,
    "candidates_after_commit": [
      "春天西瓜",
      "cptmxigw"
    ],
    "rank_before": 1,
    "rank_after": 1,
    "pass_reason": "phrase ranked #1 in top 6 after learning",
    "replay_first_stdout": "cptmxigw\t3.808\t春天西瓜\tcptmxigw\t春天\t村田\t春头\t春条\t椿庭\t春蜓\t产品图片\t测评体系\t冲破天际\t参评条件\t产品拓展\t春桃\t春台\t寸头\t村头\t存托\t春堂\t村童\t纯铜\t寸土\t村屯\t寸铁\t纯铁\t产品特点\t产品推介\t产品推广\t词频调整\t词频统计\n",
    "replay_commit_stdout": "cptmxigw\t1.859\t春天西瓜\tcptmxigw\t春天\t村田\t春头\t春条\t椿庭\t春蜓\t产品图片\t测评体系\t冲破天际\t参评条件\t产品拓展\t春桃\t春台\t寸头\t村头\t存托\t春堂\t村童\t纯铜\t寸土\t村屯\t寸铁\t纯铁\t产品特点\t产品推介\t产品推广\t词频调整\t词频统计\n@commit\t春天西瓜\n",
    "replay_second_stdout": "cptmxigw\t0.713\t春天西瓜\tcptmxigw\n"
  },
  "sandbox": "/dev/shm/sbzr-learning-dc8nkieo/user",
  "exit_code": 0
}

--- Stage 3 Learning Test: PASS ---
Phrase: 春天西瓜 | Code: cptmxigw
Rank before: 1 | Rank after: 1
Output: analysis/lexicon-quality/learning.final.json
```
