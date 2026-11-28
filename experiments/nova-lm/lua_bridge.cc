// SPDX-License-Identifier: GPL-3.0-only
// Uses Nova IME's upstream GPT-2 scorer; see README for source revision.
#include <cstdint>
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
    if ((*h)->load(path, threads)) return 1;
  } catch (...) {}
  lua_pushnil(L);
  return 1;
}
int score(lua_State *L) {
  auto h = static_cast<Holder>(luaL_checkudata(L, 1, tag));
  luaL_checktype(L, 2, LUA_TTABLE);
  const auto count = lua_rawlen(L, 2);
  if (!*h || count < 2 || count > 12) return 0;
  auto &s = **h;
  try {
    std::vector<std::vector<int>> inputs;
    for (size_t i = 1; i <= count; ++i) {
      lua_rawgeti(L, 2, i);
      size_t n = 0;
      const char *text = lua_tolstring(L, -1, &n);
      if (!text || n < 12 || n > 96 || n % 3) return 0;
      auto &ids = inputs.emplace_back();
      for (size_t at = 0; at < n; at += 3) {
        auto it = s.ids.find(std::string(text + at, 3));
        if (it == s.ids.end()) return 0; // no unknown-token promotion
        ids.push_back(it->second);
      }
      lua_pop(L, 1);
    }
    s.lm.truncate(0);
    const int root = s.lm.add(-1, s.cls);
    if (root < 0) return 0;
    std::map<std::pair<int, int>, int> tree;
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
        if (insert) it->second = s.lm.add(parent, tok);
        if (it->second < 0) return 0;
        parent = it->second;
      }
    }
    s.lm.flush();
    lua_createtable(L, count, 0);
    for (size_t i = 0; i < count; ++i) {
      double sum = 0;
      for (size_t j = 0; j < inputs[i].size(); ++j) sum += s.lm.logp(parents[i][j], inputs[i][j]);
      if (!std::isfinite(sum)) return 0;
      lua_pushnumber(L, sum / inputs[i].size());
      lua_rawseti(L, -2, i + 1);
    }
    return 1;
  } catch (...) { return 0; }
}
}

extern "C" int luaopen_sbzr_nova_native(lua_State *L) {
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
