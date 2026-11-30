// SPDX-License-Identifier: GPL-3.0-only
// Uses Nova IME's upstream GPT-2 scorer; see README for source revision.
#include <cstdint>
#include <chrono>
#include <future>
#include <thread>
#include "tree_lm.h"
#include <map>
#include <unordered_map>
extern "C" {
#include <lua.h>
#include <lauxlib.h>
}

namespace {
constexpr const char *tag = "sbzr.nova.scorer";
struct Scorer {
  nova_lm::TreeLM lm;
  std::unordered_map<std::string, int> ids;
  int cls = -1;
  bool reuse_prefix = false;
  std::map<std::pair<int, int>, int> prefix_tree;
  using Batch = std::vector<std::vector<int>>;
  std::future<std::vector<double>> pending;
  std::thread worker;
  Batch pending_inputs;
  size_t pending_prefix = 0;
  std::map<Batch, std::vector<double>> cache;
  size_t calls = 0, hits = 0, busy_skips = 0, timeouts = 0, launched = 0;
  void remember(const Batch &inputs, const std::vector<double> &scores) {
    if (inputs.size() != scores.size()) return;
    if (cache.size() >= 32 && cache.find(inputs) == cache.end()) cache.clear();
    cache[inputs] = scores;
  }
  ~Scorer() { if (worker.joinable()) worker.join(); }
  std::vector<double> evaluate(const Batch &inputs, size_t prefix_length);
  bool load(const char *path, int threads) {
    if (!lm.load(path, threads, 512)) return false;
    int i = 0;
    for (const auto &tok : lm.tokens()) {
      if (tok == "[CLS]") cls = i;
      ids.emplace(tok, i++);
    }
    return cls >= 0;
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
  const int threads = luaL_optinteger(L, 2, 4) == 6 ? 6 : 4;
  auto h = static_cast<Holder>(lua_newuserdata(L, sizeof(Scorer *)));
  *h = nullptr;
  luaL_getmetatable(L, tag);
  lua_setmetatable(L, -2);
  try {
    *h = new Scorer;
    (*h)->reuse_prefix = lua_toboolean(L, 3);
    if ((*h)->load(path, threads)) return 1;
  } catch (...) {}
  lua_pushnil(L);
  return 1;
}
int score_impl(lua_State *L, bool bounded, bool contextual = false) {
  auto h = static_cast<Holder>(luaL_checkudata(L, 1, tag));
  const int table_arg = 2;
  luaL_checktype(L, table_arg, LUA_TTABLE);
  const auto count = lua_rawlen(L, table_arg);
  const auto wait_ms = bounded ? luaL_checkinteger(L, contextual ? 4 : 3) : 0;
  if (!*h || count < 2 || count > 12) return 0;
  std::vector<int> prefix;
  if (contextual) {
    size_t n = 0;
    const char *context = luaL_checklstring(L, 3, &n);
    if (n > 96) return 0;
    for (size_t at = 0; at < n;) {
      const unsigned char lead = static_cast<unsigned char>(context[at]);
      const size_t width = lead < 0x80 ? 1 : (lead & 0xe0) == 0xc0 ? 2 :
                           (lead & 0xf0) == 0xe0 ? 3 : (lead & 0xf8) == 0xf0 ? 4 : 0;
      if (!width || at + width > n) return 0;
      for (size_t i = 1; i < width; ++i)
        if ((static_cast<unsigned char>(context[at + i]) & 0xc0) != 0x80) return 0;
      auto it = (*h)->ids.find(std::string(context + at, width));
      if (it == (*h)->ids.end()) return 0;
      prefix.push_back(it->second);
      at += width;
    }
  }
  if (bounded && (wait_ms < 1 || wait_ms > 16)) return 0;
  auto &s = **h;
  try {
    ++s.calls;
    if (s.worker.joinable() && s.pending.wait_for(std::chrono::milliseconds(0)) == std::future_status::ready) {
      s.worker.join();
      auto completed = s.pending.get();
      s.remember(s.pending_inputs, completed);
      s.pending_inputs.clear();
    }
    Scorer::Batch inputs;
    size_t required_nodes = 1;
    for (size_t i = 1; i <= count; ++i) {
      lua_rawgeti(L, table_arg, i);
      size_t n = 0;
      const char *text = lua_tolstring(L, -1, &n);
      if (!text || n == 0 || n > 195 || n % 3) return 0;
      // Contextual scoring accepts any non-empty prompt so that full-pinyin
      // words such as 你好 (two characters) can be scored. The legacy
      // non-contextual path keeps the four-character floor used by double
      // pinyin, where the Lua gate already filters shorter candidates.
      const size_t total_chars = prefix.size() + n / 3;
      if (contextual ? total_chars < 1 : total_chars < 4) return 0;
      // The model tree has 512 cells. Reject the whole batch before touching
      // it if even the conservative no-sharing bound exceeds capacity.
      required_nodes += prefix.size() + n / 3 - 1;
      if (required_nodes > 512) return 0;
      auto &ids = inputs.emplace_back(prefix);
      for (size_t at = 0; at < n; at += 3) {
        auto it = s.ids.find(std::string(text + at, 3));
        if (it == s.ids.end()) return 0; // no unknown-token promotion
        ids.push_back(it->second);
      }
      lua_pop(L, 1);
    }
    std::vector<double> scores;
    const auto cached = s.cache.find(inputs);
    if (cached != s.cache.end()) {
      ++s.hits;
      scores = cached->second;
    } else if (s.worker.joinable()) {
      ++s.busy_skips;
      return 0;
    } else if (wait_ms) {
      ++s.launched;
      s.pending_inputs = inputs;
      const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(wait_ms);
      s.pending_prefix = contextual ? prefix.size() : 0;
      const auto prefix_length = s.pending_prefix;
      std::packaged_task<std::vector<double>()> task([&s, batch = std::move(inputs), prefix_length] { return s.evaluate(batch, prefix_length); });
      s.pending = task.get_future();
      s.worker = std::thread(std::move(task));
      if (s.pending.wait_until(deadline) != std::future_status::ready) { ++s.timeouts; return 0; }
      s.worker.join();
      const bool late = std::chrono::steady_clock::now() >= deadline;
      scores = s.pending.get();
      s.remember(s.pending_inputs, scores);
      s.pending_inputs.clear();
      if (late) { ++s.timeouts; return 0; }
    } else {
      ++s.launched;
      scores = s.evaluate(inputs, contextual ? prefix.size() : 0);
      s.remember(inputs, scores);
    }
    if (scores.size() != count) return 0;
    lua_createtable(L, count, 0);
    for (size_t i = 0; i < count; ++i) {
      lua_pushnumber(L, scores[i]);
      lua_rawseti(L, -2, i + 1);
    }
    return 1;
  } catch (...) { return 0; }
}

int stats(lua_State *L) {
  auto h = static_cast<Holder>(luaL_checkudata(L, 1, tag));
  if (!*h) return 0;
  lua_newtable(L);
  auto field = [&](const char *key, size_t value) { lua_pushinteger(L, value); lua_setfield(L, -2, key); };
  field("calls", (*h)->calls); field("hits", (*h)->hits); field("busy_skips", (*h)->busy_skips);
  field("timeouts", (*h)->timeouts); field("launched", (*h)->launched);
  return 1;
}

int score(lua_State *L) { return score_impl(L, false); }
int score_bounded(lua_State *L) { return score_impl(L, true); }
int score_context(lua_State *L) { return score_impl(L, false, true); }

std::vector<double> Scorer::evaluate(const Batch &inputs, size_t prefix_length) {
    size_t reserve = 0;
    for (const auto &ids : inputs) reserve += ids.size() - 1;
    if (!reuse_prefix || lm.size() + reserve + 1 > 512) {
      lm.truncate(0);
      prefix_tree.clear();
    }
    const int root = lm.size() ? 0 : lm.add(-1, cls);
    if (root < 0) return {};
    auto &tree = prefix_tree;
    std::vector<std::vector<int>> parents;
    for (const auto &ids : inputs) {
      auto &chain = parents.emplace_back();
      int parent = root;
      for (size_t j = 0; j < ids.size(); ++j) {
        chain.push_back(parent);
        // The last token is scored from its parent; it needs no forward pass.
        if (j + 1 == ids.size()) break;
        const int tok = ids[j];
        auto [it, insert] = tree.emplace(std::make_pair(parent, tok), -1);
        if (insert) it->second = lm.add(parent, tok);
        if (it->second < 0) return {};
        parent = it->second;
      }
    }
    lm.flush();
    std::vector<double> scores;
    for (size_t i = 0; i < inputs.size(); ++i) {
      double sum = 0;
      for (size_t j = prefix_length; j < inputs[i].size(); ++j) sum += lm.logp(parents[i][j], inputs[i][j]);
      if (!std::isfinite(sum)) return {};
      scores.push_back(sum / (inputs[i].size() - prefix_length));
    }
    return scores;
}
}

extern "C"
#ifdef _WIN32
__declspec(dllexport)
#endif
int luaopen_sbzr_nova_native(lua_State *L) {
  if (luaL_newmetatable(L, tag)) {
    lua_pushcfunction(L, gc);
    lua_setfield(L, -2, "__gc");
    lua_pushvalue(L, -1);
    lua_setfield(L, -2, "__index");
    lua_pushcfunction(L, score);
    lua_setfield(L, -2, "score");
    lua_pushcfunction(L, score_bounded);
    lua_setfield(L, -2, "score_bounded");
    lua_pushcfunction(L, score_context);
    lua_setfield(L, -2, "score_context");
    lua_pushcfunction(L, stats);
    lua_setfield(L, -2, "stats");
  }
  lua_pop(L, 1);
  lua_newtable(L);
  lua_pushcfunction(L, load);
  lua_setfield(L, -2, "load");
  return 1;
}
