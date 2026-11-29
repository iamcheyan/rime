// SPDX-License-Identifier: MIT
// High-performance candidate reranker for Japanese Rime using Zenzai (zenz) GGUF models.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#include "llama.h"

extern "C" {
#include <lua.h>
#include <lauxlib.h>
}

namespace {
constexpr const char *tag = "sbzr.japanese.gpt2";

void quiet_log(enum ggml_log_level, const char *, void *) {}

bool is_pure_kana(const std::string &s) {
  if (s.empty()) return false;
  size_t i = 0;
  while (i < s.size()) {
    unsigned char c1 = (unsigned char)s[i];
    if (c1 == 0xE3 && i + 2 < s.size()) {
      unsigned char c2 = (unsigned char)s[i + 1];
      unsigned char c3 = (unsigned char)s[i + 2];
      uint32_t cp = ((c1 & 0x0F) << 12) | ((c2 & 0x3F) << 6) | (c3 & 0x3F);
      if ((cp >= 0x3041 && cp <= 0x3096) || (cp >= 0x30A1 && cp <= 0x30FA) || cp == 0x30FC) {
        i += 3;
        continue;
      }
      return false;
    }
    return false;
  }
  return true;
}

// Convert hiragana UTF-8 string to katakana UTF-8 string
std::string hiragana_to_katakana(const std::string &src) {
  std::string dst;
  dst.reserve(src.size());
  size_t i = 0;
  while (i < src.size()) {
    unsigned char c1 = (unsigned char)src[i];
    if (c1 == 0xE3 && i + 2 < src.size()) {
      unsigned char c2 = (unsigned char)src[i + 1];
      unsigned char c3 = (unsigned char)src[i + 2];
      // Hiragana: U+3041 (E3 81 81) to U+3096 (E3 82 96)
      // Katakana: U+30A1 (E3 82 A1) to U+30F6 (E3 83 B6)
      uint32_t cp = ((c1 & 0x0F) << 12) | ((c2 & 0x3F) << 6) | (c3 & 0x3F);
      if (cp >= 0x3041 && cp <= 0x3096) {
        uint32_t kcp = cp + 0x60;
        dst.push_back((char)(0xE0 | ((kcp >> 12) & 0x0F)));
        dst.push_back((char)(0x80 | ((kcp >> 6) & 0x3F)));
        dst.push_back((char)(0x80 | (kcp & 0x3F)));
        i += 3;
        continue;
      }
    }
    dst.push_back(src[i++]);
  }
  return dst;
}

struct Scorer {
  llama_model *model = nullptr;
  llama_context *ctx = nullptr;
  const llama_vocab *vocab = nullptr;

  // Single-entry fast cache
  std::string cached_prompt;
  std::vector<float> cached_logits;

  Scorer() {
    llama_log_set(quiet_log, nullptr);
    llama_backend_init();
  }

  ~Scorer() {
    if (ctx) llama_free(ctx);
    if (model) llama_model_free(model);
    llama_backend_free();
  }

  bool load(const char *path, int threads) {
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    model = llama_model_load_from_file(path, mp);
    if (!model) return false;

    auto cp = llama_context_default_params();
    cp.n_ctx = 512;
    cp.n_batch = 512;
    cp.n_threads = std::clamp(threads, 1, 8);
    cp.n_threads_batch = cp.n_threads;
    ctx = llama_init_from_model(model, cp);
    vocab = llama_model_get_vocab(model);
    return ctx && vocab;
  }

  std::vector<llama_token> tokenize(const std::string &text, bool add_special) {
    std::vector<llama_token> ids(text.size() * 2 + 32);
    int n = llama_tokenize(vocab, text.data(), (int32_t)text.size(), ids.data(), (int32_t)ids.size(), add_special, true);
    if (n < 0) return {};
    ids.resize(n);
    return ids;
  }

  // Evaluate prompt once and return next-token logits at \uEE01
  const float *forward_prompt(const std::string &context, const std::string &reading) {
    // Zenzai v3 prompt: \uEE02<context>\uEE00<katakana_reading>\uEE01
    // UTF-8 bytes: \uEE00 = \xEE\xB8\x80, \uEE01 = \xEE\xB8\x81, \uEE02 = \xEE\xB8\x82
    std::string prompt;
    if (!context.empty()) {
      prompt = "\xEE\xB8\x82" + context + "\xEE\xB8\x80" + reading + "\xEE\xB8\x81";
    } else {
      prompt = "\xEE\xB8\x80" + reading + "\xEE\xB8\x81";
    }

    if (prompt == cached_prompt && !cached_logits.empty()) {
      return cached_logits.data();
    }

    auto tokens = tokenize(prompt, false);
    if (tokens.empty() || tokens.size() > 400) return nullptr;

    llama_memory_clear(llama_get_memory(ctx), true);

    auto batch = llama_batch_init((int)tokens.size(), 0, 1);
    for (size_t i = 0; i < tokens.size(); ++i) {
      batch.token[i] = tokens[i];
      batch.pos[i] = (int32_t)i;
      batch.n_seq_id[i] = 1;
      batch.seq_id[i][0] = 0;
      batch.logits[i] = (i + 1 == tokens.size()) ? 1 : 0;
    }
    batch.n_tokens = (int32_t)tokens.size();

    int rc = llama_decode(ctx, batch);
    llama_batch_free(batch);
    if (rc != 0) return nullptr;

    const float *raw_logits = llama_get_logits_ith(ctx, (int)tokens.size() - 1);
    if (!raw_logits) return nullptr;

    int n_vocab = llama_vocab_n_tokens(vocab);
    cached_prompt = prompt;
    cached_logits.assign(raw_logits, raw_logits + n_vocab);
    return cached_logits.data();
  }

  float score_candidate(const float *logits, const std::string &cand) {
    if (!logits) return -INFINITY;
    auto tokens = tokenize(cand, false);
    if (tokens.empty()) return -INFINITY;

    // The primary token logit at \uEE01
    float score = logits[tokens[0]];
    return score;
  }
};

using Holder = Scorer **;

int gc(lua_State *L) {
  auto h = static_cast<Holder>(lua_touserdata(L, 1));
  delete *h;
  *h = nullptr;
  return 0;
}

int load(lua_State *L) {
  const char *path = luaL_checkstring(L, 1);
  int threads = std::clamp((int)luaL_optinteger(L, 2, 4), 1, 8);
  auto h = static_cast<Holder>(lua_newuserdata(L, sizeof(Scorer *)));
  *h = nullptr;
  luaL_getmetatable(L, tag);
  lua_setmetatable(L, -2);
  try {
    *h = new Scorer;
    if ((*h)->load(path, threads)) return 1;
  } catch (...) {}
  lua_pushnil(L);
  return 1;
}

// score(context, [reading,] candidates_table)
int score(lua_State *L) {
  auto h = static_cast<Holder>(luaL_checkudata(L, 1, tag));
  if (!*h) return 0;

  size_t context_len = 0;
  const char *context_ptr = luaL_checklstring(L, 2, &context_len);
  std::string context(context_ptr, context_len);

  std::string reading;
  int table_index = 3;
  if (lua_type(L, 3) == LUA_TSTRING && lua_type(L, 4) == LUA_TTABLE) {
    size_t reading_len = 0;
    const char *r_ptr = lua_tolstring(L, 3, &reading_len);
    reading = std::string(r_ptr, reading_len);
    table_index = 4;
  } else if (lua_type(L, 3) != LUA_TTABLE) {
    return 0;
  }

  size_t n = lua_rawlen(L, table_index);
  if (n < 2 || n > 64) return 0;

  std::vector<std::string> candidates;
  candidates.reserve(n);
  for (size_t i = 1; i <= n; ++i) {
    lua_rawgeti(L, table_index, i);
    size_t len = 0;
    const char *s = lua_tolstring(L, -1, &len);
    candidates.push_back((s && len > 0) ? std::string(s, len) : "");
    lua_pop(L, 1);
  }

  // If reading was not provided, attempt to infer from a pure kana candidate
  if (reading.empty()) {
    for (const auto &c : candidates) {
      if (is_pure_kana(c)) {
        reading = hiragana_to_katakana(c);
        break;
      }
    }
  } else {
    reading = hiragana_to_katakana(reading);
  }

  try {
    const float *logits = (*h)->forward_prompt(context, reading);
    lua_createtable(L, (int)n, 0);
    for (size_t i = 0; i < n; ++i) {
      float val = (*h)->score_candidate(logits, candidates[i]);
      lua_pushnumber(L, val);
      lua_rawseti(L, -2, (lua_Integer)i + 1);
    }
    return 1;
  } catch (...) {
    return 0;
  }
}
}

extern "C"
#ifdef _WIN32
__declspec(dllexport)
#endif
int luaopen_sbzr_japanese_native(lua_State *L) {
  if (luaL_newmetatable(L, tag)) {
    lua_pushcfunction(L, gc);
    lua_setfield(L, -2, "__gc");
    lua_pushvalue(L, -1);
    lua_setfield(L, -2, "__index");
    lua_pushcfunction(L, score);
    lua_setfield(L, -2, "score");
  }
  lua_pop(L, 1);
  lua_newtable(L);
  lua_pushcfunction(L, load);
  lua_setfield(L, -2, "load");
  return 1;
}
