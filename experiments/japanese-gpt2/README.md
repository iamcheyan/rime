# Zenzai Japanese Neural IME candidate reranker (macOS)

An opt-in `jaroomaji` candidate reranker powered by [`Miwa-Keita/zenz-v3.2-small-gguf`](https://huggingface.co/Miwa-Keita/zenz-v3.2-small-gguf) (Apache-2.0). Zenzai is a character-level neural language model fine-tuned specifically for Japanese Kana-Kanji conversion (IME), widely used in modern offline Japanese IMEs like `azooKey on macOS`, `RomKana`, and `fcitx5-zenzai`.

Unlike general text generation models, Zenzai conditions directly on both the preceding context and the current reading:
```text
\uEE02<context>\uEE00<katakana_reading>\uEE01
```
This enables single-forward O(1) evaluation in `llama.cpp` (2–8 ms per keystroke on Apple Silicon) and eliminates the severe normalization bias and multi-candidate decode latency of general-purpose text generators.

## Install on macOS

To install or switch between model variants:

```sh
# Recommended: Small model (~70MB, Q5_K_M, higher accuracy, ~8ms latency)
python3 scripts/install-japanese-gpt2.py --model small

# Or: XSmall model (~20MB, Q5_K_M, ultra-fast, ~2.5ms latency)
python3 scripts/install-japanese-gpt2.py --model xsmall
```

The script verifies and patches llama.cpp with `gpt2-small-japanese-char` pre-tokenizer support, builds the native library `sbzr_japanese_native`, links it with Fcitx5's librime runtime in `sbzr-japanese-local/`, and restarts Fcitx5.

## Try it

1. In a text field, switch to `jaroomaji`.
2. Press **Ctrl+Shift+J** to toggle `GPT‑2オフ` / `GPT‑2オン` (or `Zenz` in candidates).
3. Type with committed or continuous context:

| Context | Reading | Promoted Candidate |
|---|---|---|
| 川にかかる | `hashi` (`ハシ`) | **橋** (bridge over river) |
| 食卓に並べた | `hashi` (`ハシ`) | **箸** (chopsticks on table) |
| 新闻社の | `kisha` (`キシャ`) | **記者** (newspaper reporter) |
| 東京から出発した | `kisha` (`キシャ`) | **汽車** (steam train departing Tokyo) |
| お取引先の | `kisha` (`キシャ`) | **貴社** (your esteemed company) |
| 今日はいい | `tenki` (`テンキ`) | **天気** (nice weather today) |
