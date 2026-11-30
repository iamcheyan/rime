#include "tree_lm.h"
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cstdio>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>

struct Probe {
  nova_lm::TreeLM lm;
  std::unordered_map<std::string, int> ids;
  std::map<std::pair<int, int>, int> tree;
  int cls = -1;

  bool load(const char *path, int threads) {
    if (!lm.load(path, threads, 512)) return false;
    int i = 0;
    for (const auto &token : lm.tokens()) {
      if (token == "[CLS]") cls = i;
      ids.emplace(token, i++);
    }
    return cls >= 0;
  }

  bool tokens(const std::string &s, std::vector<int> &out) {
    if (s.empty()) return false;
    for (size_t at = 0; at < s.size();) {
      const unsigned char lead = static_cast<unsigned char>(s[at]);
      const size_t width = lead < 0x80 ? 1 : (lead & 0xe0) == 0xc0 ? 2 :
                           (lead & 0xf0) == 0xe0 ? 3 : (lead & 0xf8) == 0xf0 ? 4 : 0;
      if (!width || at + width > s.size()) return false;
      auto it = ids.find(s.substr(at, width));
      if (it == ids.end()) return false;
      out.push_back(it->second);
      at += width;
    }
    return true;
  }

  bool score(const std::string &context, const std::vector<std::string> &candidates,
             std::vector<double> &scores, double &elapsed_ms) {
    const auto request_start = std::chrono::steady_clock::now();
    std::vector<int> prefix;
    if (!tokens(context, prefix) || prefix.empty() || candidates.size() < 2 || candidates.size() > 12) return false;
    lm.truncate(0);
    tree.clear();
    const int root = lm.add(-1, cls);
    if (root < 0) return false;
    int parent = root;
    for (int token : prefix) {
      auto [it, fresh] = tree.emplace(std::make_pair(parent, token), -1);
      if (fresh) it->second = lm.add(parent, token);
      if (it->second < 0) return false;
      parent = it->second;
    }
    std::vector<std::vector<int>> suffixes;
    std::vector<std::vector<int>> parents;
    for (const auto &candidate : candidates) {
      auto &suffix = suffixes.emplace_back();
      if (!tokens(candidate, suffix)) return false;
      auto &chain = parents.emplace_back();
      int node = parent;
      for (size_t i = 0; i < suffix.size(); ++i) {
        chain.push_back(node);
        if (i + 1 == suffix.size()) break;
        auto [it, fresh] = tree.emplace(std::make_pair(node, suffix[i]), -1);
        if (fresh) it->second = lm.add(node, suffix[i]);
        if (it->second < 0) return false;
        node = it->second;
      }
    }
    lm.flush();
    for (size_t i = 0; i < suffixes.size(); ++i) {
      double sum = 0;
      for (size_t j = 0; j < suffixes[i].size(); ++j) sum += lm.logp(parents[i][j], suffixes[i][j]);
      scores.push_back(sum / suffixes[i].size());
    }
    elapsed_ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - request_start).count();
    return true;
  }
};

int main(int argc, char **argv) {
  if (argc < 2 || argc > 3) { std::fprintf(stderr, "usage: context_probe MODEL.gguf [THREADS]\n"); return 2; }
  const int threads = argc == 3 ? std::max(1, std::atoi(argv[2])) : 4;
  Probe model;
  if (!model.load(argv[1], threads)) { std::fprintf(stderr, "model_load_failed\n"); return 1; }
  struct Case { const char *label; const char *context; std::vector<std::string> candidates; const char *expected; };
  const std::vector<Case> cases = {
    {"career_context_set", "他毕业后开始自己", {"失业", "视野", "实业", "事业", "四爷", "四野", "十页", "侍夜", "诗页", "司业", "嗣业", "师爷"}, "事业"},
    {"career", "她毕业后开始自己的", {"事业", "视野"}, "事业"},
    {"horizon", "登上山顶可以开阔", {"事业", "视野"}, "视野"},
    {"matter", "他昨天刚做了一件", {"事", "是", "市", "试", "室", "世", "师", "诗"}, "事"},
    {"city", "这座", {"市", "事", "是", "试", "室", "世", "师", "诗"}, "市"},
    {"exam", "这次考试要", {"试", "事", "是", "市", "室", "世", "师", "诗"}, "试"},
    {"teacher", "我去找", {"师", "市", "事", "是", "试", "室", "世", "诗"}, "师"},
    {"poem", "唐代的", {"诗", "师", "市", "事", "是", "试", "室", "世"}, "诗"},
  };
  for (const auto &tc : cases) {
    std::vector<double> scores;
    double ms = 0;
    if (!model.score(tc.context, tc.candidates, scores, ms)) {
      std::printf("%s\tSCORE_FAILED\n", tc.label); continue;
    }
    size_t best = 0, want = tc.candidates.size();
    for (size_t i = 0; i < scores.size(); ++i) {
      if (scores[i] > scores[best]) best = i;
      if (tc.candidates[i] == tc.expected) want = i;
    }
    std::printf("%s\t%s\t%s\t%.4f\t%.2fms\n", tc.label, tc.context, tc.candidates[best].c_str(),
                want < scores.size() ? scores[want] : 0.0, ms);
    for (size_t i = 0; i < scores.size(); ++i)
      std::printf("  %s\t%.4f\t%s\n", tc.candidates[i].c_str(), scores[i], i == best ? "top" : "");
  }
}
