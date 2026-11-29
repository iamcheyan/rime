#include <chrono>
#include <cstdio>
#include <string>
#include <vector>
#include "llama.h"

struct TestCase {
  std::string context;
  std::string reading;
  std::vector<std::string> candidates;
  std::string expected;
};

int main(int argc, char **argv) { if (argc < 2) return 1;
  llama_backend_init();
  auto mp = llama_model_default_params();
  mp.n_gpu_layers = 0;
  llama_model *model = llama_model_load_from_file(argv[1], mp);
  auto cp = llama_context_default_params();
  cp.n_ctx = 512; cp.n_batch = 512; cp.n_threads = 4;
  llama_context *ctx = llama_init_from_model(model, cp);
  const llama_vocab *vocab = llama_model_get_vocab(model);

  auto tokenize = [&](const std::string &text) {
    std::vector<llama_token> ids(text.size() * 2 + 32);
    int n = llama_tokenize(vocab, text.data(), (int32_t)text.size(), ids.data(), (int32_t)ids.size(), false, true);
    ids.resize(n);
    return ids;
  };

  std::vector<TestCase> cases = {
    {"川にかかる", "ハシ", {"橋", "箸", "端", "はし"}, "橋"},
    {"食卓に並べた", "ハシ", {"箸", "橋", "端", "はし"}, "箸"},
    {"東京から出発した", "キシャ", {"汽車", "記者", "貴社"}, "汽車"},
    {"新聞社の", "キシャ", {"記者", "汽車", "貴社"}, "記者"},
    {"お取引先の", "キシャ", {"貴社", "記者", "汽車"}, "貴社"},
    {"今日はいい", "テンキ", {"天気", "転機", "てんき"}, "天気"},
    {"道路の", "ハシ", {"端", "橋", "箸"}, "端"},
  };

  printf("=== Running Zenzai Verification Test ===\n\n");
  int passed = 0;
  for (const auto &tc : cases) {
    std::string prompt;
    if (!tc.context.empty()) {
      prompt = "\xEE\xB8\x82" + tc.context + "\xEE\xB8\x80" + tc.reading + "\xEE\xB8\x81";
    } else {
      prompt = "\xEE\xB8\x80" + tc.reading + "\xEE\xB8\x81";
    }
    auto tokens = tokenize(prompt);
    llama_memory_clear(llama_get_memory(ctx), true);
    auto batch = llama_batch_init((int)tokens.size(), 0, 1);
    for (size_t i = 0; i < tokens.size(); ++i) {
      batch.token[i] = tokens[i];
      batch.pos[i] = i;
      batch.n_seq_id[i] = 1;
      batch.seq_id[i][0] = 0;
      batch.logits[i] = (i + 1 == tokens.size()) ? 1 : 0;
    }
    batch.n_tokens = (int)tokens.size();

    auto t0 = std::chrono::high_resolution_clock::now();
    llama_decode(ctx, batch);
    auto t1 = std::chrono::high_resolution_clock::now();
    double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

    const float *logits = llama_get_logits_ith(ctx, (int)tokens.size() - 1);

    std::string best_cand;
    float best_logit = -1e9;
    printf("Context: [%s] + Reading: [%s] (%.2f ms)\n", tc.context.c_str(), tc.reading.c_str(), ms);
    for (const auto &cand : tc.candidates) {
      auto cand_tokens = tokenize(cand);
      float logit = cand_tokens.empty() ? -1e9 : logits[cand_tokens[0]];
      printf("  - %-8s: logit = %.2f\n", cand.c_str(), logit);
      if (logit > best_logit) {
        best_logit = logit;
        best_cand = cand;
      }
    }
    bool ok = (best_cand == tc.expected);
    printf("  Result: %s (Expected: %s) -> %s\n\n", best_cand.c_str(), tc.expected.c_str(), ok ? "PASS" : "FAIL");
    if (ok) passed++;
    llama_batch_free(batch);
  }

  printf("Summary: %d / %zu passed\n", passed, cases.size());
  llama_free(ctx); llama_model_free(model); llama_backend_free();
  return (passed == (int)cases.size()) ? 0 : 1;
}
