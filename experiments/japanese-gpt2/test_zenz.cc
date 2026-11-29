#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include "llama.h"

int main(int argc, char **argv) {
  const char *model_path = argc > 1 ? argv[1] : "/Users/tetsuya/.local/share/japanese-gpt2/zenz/zenz-v3.2-xsmall-Q5_K_M.gguf";
  llama_backend_init();

  auto mp = llama_model_default_params();
  mp.n_gpu_layers = 0;
  llama_model *model = llama_model_load_from_file(model_path, mp);
  if (!model) {
    fprintf(stderr, "Failed to load model: %s\n", model_path);
    return 1;
  }

  auto cp = llama_context_default_params();
  cp.n_ctx = 512;
  cp.n_batch = 512;
  cp.n_threads = 4;
  llama_context *ctx = llama_init_from_model(model, cp);
  const llama_vocab *vocab = llama_model_get_vocab(model);
  if (!ctx || !vocab) {
    fprintf(stderr, "Failed to create context or vocab\n");
    return 1;
  }

  // Tokenize helper
  auto tokenize = [&](const std::string &text, bool add_special) {
    std::vector<llama_token> ids(text.size() * 2 + 32);
    int n = llama_tokenize(vocab, text.data(), (int32_t)text.size(), ids.data(), (int32_t)ids.size(), add_special, true);
    if (n < 0) return std::vector<llama_token>{};
    ids.resize(n);
    return ids;
  };

  // Zenz prompt format:
  // v3 prompt format: \uEE02<context>\uEE00<reading>\uEE01
  // In UTF-8:
  // \uEE00 is \xEE\xB8\x80
  // \uEE01 is \xEE\xB8\x81
  // \uEE02 is \xEE\xB8\x82
  std::string context = "川にかかる";
  std::string reading = "ハシ";
  std::string prompt = "\xEE\xB8\x82" + context + "\xEE\xB8\x80" + reading + "\xEE\xB8\x81";

  auto prompt_tokens = tokenize(prompt, false);
  printf("Prompt: %s\n", prompt.c_str());
  printf("Prompt tokens count: %zu\nTokens: ", prompt_tokens.size());
  for (auto t : prompt_tokens) {
    char piece[128] = {0};
    llama_token_to_piece(vocab, t, piece, sizeof(piece), 0, false);
    printf("[%d: %s] ", t, piece);
  }
  printf("\n\n");

  std::vector<std::string> candidates = {"橋", "箸", "端", "はし", "波斯", "派し"};

  // Measure single forward pass
  auto t0 = std::chrono::high_resolution_clock::now();

  auto batch = llama_batch_init((int)prompt_tokens.size(), 0, 1);
  for (size_t i = 0; i < prompt_tokens.size(); ++i) {
    batch.token[i] = prompt_tokens[i];
    batch.pos[i] = i;
    batch.n_seq_id[i] = 1;
    batch.seq_id[i][0] = 0;
    batch.logits[i] = (i + 1 == prompt_tokens.size()) ? 1 : 0;
  }
  batch.n_tokens = (int32_t)prompt_tokens.size();

  int rc = llama_decode(ctx, batch);
  auto t1 = std::chrono::high_resolution_clock::now();
  double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
  printf("Decode returned %d in %.2f ms\n", rc, ms);

  if (rc == 0) {
    // Get logits at the end of prompt (\uEE01)
    const float *logits = llama_get_logits_ith(ctx, (int)prompt_tokens.size() - 1);
    int n_vocab = llama_vocab_n_tokens(vocab);

    // Find top predicted token
    int top_tok = 0;
    float max_logit = logits[0];
    for (int i = 1; i < n_vocab; ++i) {
      if (logits[i] > max_logit) {
        max_logit = logits[i];
        top_tok = i;
      }
    }
    char piece[128] = {0};
    llama_token_to_piece(vocab, top_tok, piece, sizeof(piece), 0, false);
    printf("Top-1 predicted token: ID %d [%s] (logit = %.2f)\n\n", top_tok, piece, max_logit);

    // Score each candidate
    printf("Scores for candidates:\n");
    for (const auto &cand : candidates) {
      auto cand_tokens = tokenize(cand, false);
      if (cand_tokens.empty()) {
        printf("  %-10s: tokenization failed\n", cand.c_str());
        continue;
      }
      // For first token logit:
      float first_logit = logits[cand_tokens[0]];
      char tok_piece[128] = {0};
      llama_token_to_piece(vocab, cand_tokens[0], tok_piece, sizeof(piece), 0, false);
      printf("  %-10s (token %d: [%s]) -> logit: %.2f\n", cand.c_str(), cand_tokens[0], tok_piece, first_logit);
    }
  }

  llama_batch_free(batch);
  llama_free(ctx);
  llama_model_free(model);
  llama_backend_free();
  return 0;
}
