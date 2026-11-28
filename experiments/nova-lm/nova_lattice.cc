// SPDX-License-Identifier: GPL-3.0-only
// Offline SBZR lattice decoding with Nova's pinned tree_lm.h. Not an IME plugin.
#include <cstdint>
#include "tree_lm.h"
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <unordered_map>

struct Edge { int end; std::string text; std::vector<int> ids; };
struct Hyp {
  int pos = 0, end = 0, at = 0, node = -1;
  const Edge *edge = nullptr;
  std::string text;
  double score = 0;
  int count = 0;
};

class Decoder {
  nova_lm::TreeLM lm;
  std::unordered_map<std::string, int> vocab;
  int cls = -1;
  double score_gap = 0;
  std::map<std::pair<int, int>, int> prefix_nodes;
  std::map<std::pair<int, int>, float> prefix_probabilities;
public:
  bool load(const char *file) {
    int threads = 6;
    if (const char *value = std::getenv("NOVA_LATTICE_THREADS")) {
      const std::string option(value);
      if (option != "1" && option != "2" && option != "4" && option != "6" && option != "8") return false;
      threads = std::stoi(option);
    }
    if (const char *value = std::getenv("NOVA_LATTICE_SCORE_GAP")) {
      char *end = nullptr;
      score_gap = std::strtod(value, &end);
      if (end == value || *end || !std::isfinite(score_gap) || score_gap < 0 || score_gap > 20) return false;
    }
    if (!lm.load(file, threads, 4096)) return false;
    if (std::getenv("NOVA_LATTICE_BACKEND_INFO")) {
      auto device = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU);
      if (device) {
        auto registry = ggml_backend_dev_backend_reg(device);
        auto features = reinterpret_cast<ggml_backend_get_features_t>(
          ggml_backend_reg_get_proc_address(registry, "ggml_backend_get_features"));
        if (features) for (auto *f = features(registry); f && f->name; ++f)
          std::cerr << "lattice-backend\t" << f->name << '\t' << f->value << '\n';
      }
    }
    int i = 0;
    for (const auto &token : lm.tokens()) {
      if (token == "[CLS]") cls = i;
      vocab.emplace(token, i++);
    }
    return cls >= 0;
  }
  bool add(std::vector<std::vector<Edge>> &graph, int start, int end, const std::string &text) {
    if (start < 0 || end <= start || end >= (int)graph.size() || text.empty() || text.size() % 3 || text.size() > 96) return false;
    Edge edge{end, text, {}};
    for (size_t at = 0; at < text.size(); at += 3) {
      const auto it = vocab.find(text.substr(at, 3));
      if (it == vocab.end()) return false;
      edge.ids.push_back(it->second);
    }
    graph[start].push_back(std::move(edge));
    return true;
  }
  // Diagnostic scoring entrypoint, completely separate from lattice search.
  // Reference text may be supplied here, never to decode().
  double score_text(const std::string &text) {
    if (text.empty() || text.size() % 3 || text.size() > 195) return -INFINITY;
    std::vector<int> tokens;
    for (size_t at = 0; at < text.size(); at += 3) {
      const auto it = vocab.find(text.substr(at, 3));
      if (it == vocab.end()) return -INFINITY;
      tokens.push_back(it->second);
    }
    prefix_nodes.clear();
    prefix_probabilities.clear();
    lm.truncate(0);
    int parent = lm.add(-1, cls);
    std::vector<int> parents;
    for (size_t i = 0; i < tokens.size(); ++i) {
      if (parent < 0) return -INFINITY;
      parents.push_back(parent);
      if (i + 1 < tokens.size()) parent = lm.add(parent, tokens[i]);
    }
    lm.flush();
    double sum = 0;
    for (size_t i = 0; i < tokens.size(); ++i) sum += lm.logp(parents[i], tokens[i]);
    return sum / tokens.size();
  }
  std::vector<Hyp> decode(const std::vector<std::vector<Edge>> &graph, int beam) {
    const int length = graph.size() - 1;
    const bool profile = std::getenv("NOVA_LATTICE_PROFILE") != nullptr;
    double flush_ms = 0, probability_ms = 0;
    size_t flush_calls = 0, score_calls = 0, score_misses = 0;
    const bool prefetch_forced = std::getenv("NOVA_LATTICE_PREFETCH_FORCED") != nullptr;
    const bool text_slots = std::getenv("NOVA_LATTICE_TEXT_SLOTS") != nullptr;
    const bool stats = std::getenv("NOVA_LATTICE_STATS") != nullptr;
    size_t paths_kept = 0, nodes_created = 0, nodes_reused = 0, node_overflow = 0;
    const bool progress_beam = std::getenv("NOVA_LATTICE_PROGRESS_BEAM") != nullptr;
    const bool memoize = std::getenv("NOVA_LATTICE_NO_MEMO") == nullptr;
    const bool prune_dead = std::getenv("NOVA_LATTICE_PRUNE_DEAD") != nullptr;
    std::vector<bool> reaches_end(graph.size(), false);
    reaches_end[length] = true;
    for (int pos = length - 1; pos >= 0; --pos) {
      for (const auto &edge : graph[pos]) {
        if (reaches_end[edge.end]) { reaches_end[pos] = true; break; }
      }
    }
    const bool reuse_prefixes = std::getenv("NOVA_LATTICE_REUSE_PREFIXES") != nullptr;
    // Leave enough room for the worst-case retained nodes for this request.
    // Node IDs never outlive a reset; both maps are invalidated together.
    int reserve_depth = 65;
    if (std::getenv("NOVA_LATTICE_ADAPT_RESERVE")) {
      // Maximum reachable output length in this exact current graph; no gold
      // text or estimated future input is used for the capacity calculation.
      std::vector<int> depths(graph.size(), -1);
      depths[0] = 0;
      reserve_depth = 0;
      for (int pos = 0; pos < length; ++pos) if (depths[pos] >= 0) {
        for (const auto &edge : graph[pos]) {
          if (!prune_dead || reaches_end[edge.end]) {
            depths[edge.end] = std::max(depths[edge.end], depths[pos] + int(edge.ids.size()));
            reserve_depth = std::max(reserve_depth, depths[edge.end]);
          }
        }
      }
      reserve_depth = std::min(65, reserve_depth);
    }
    const int reserve = reserve_depth * beam * (progress_beam ? 8 : 1) + 1;
    if (!reuse_prefixes || lm.size() + reserve > 4096 || prefix_probabilities.size() > 65536) {
      if (stats) std::cerr << "lattice-reset\t" << lm.size() << '\t' << reserve << '\n';
      lm.truncate(0);
      prefix_nodes.clear();
      prefix_probabilities.clear();
    }
    const int root = lm.size() ? 0 : lm.add(-1, cls);
    if (root < 0) return {};
    std::vector<Hyp> active(1);
    active[0].node = root;
    std::vector<Hyp> completed;
    for (int depth = 0; depth < 65 && !active.empty(); ++depth) {
      // Speculatively batch the next two forced in-word states. Search and
      // pruning still run one character at a time. Extra states are reusable,
      // but never become candidates unless selected by the normal search.
      // Keep a conservative spare capacity; otherwise do no prefetching.
      if (prefetch_forced && reuse_prefixes && lm.size() + reserve + int(active.size()) * 2 < 4096) {
        for (const auto &hyp : active) {
          if (!hyp.edge) continue;
          int parent = hyp.node;
          for (int at = hyp.at; at < std::min(hyp.at + 2, int(hyp.edge->ids.size())); ++at) {
            auto [it, fresh] = prefix_nodes.emplace(std::make_pair(parent, hyp.edge->ids[at]), -1);
            if (fresh) it->second = lm.add(parent, hyp.edge->ids[at]);
            if (it->second < 0) break;
            parent = it->second;
          }
        }
      }
      const auto flush_start = profile ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
      lm.flush();
      if (profile) {
        flush_ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - flush_start).count();
        ++flush_calls;
      }
      struct Step { Hyp hyp; int token; };
      std::vector<Step> proposed;
      std::map<std::pair<int, int>, float> probabilities;
      auto evaluate_logp = [&](int node, int token) {
        const auto start = profile ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
        float result = lm.logp(node, token);
        if (profile) {
          probability_ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
          ++score_misses;
        }
        return result;
      };
      auto logp = [&](int node, int token) {
        if (profile) ++score_calls;
        if (!memoize) return evaluate_logp(node, token);
        auto &cache = reuse_prefixes ? prefix_probabilities : probabilities;
        auto [it, fresh] = cache.emplace(std::make_pair(node, token), 0.0f);
        if (fresh) it->second = evaluate_logp(node, token);
        return it->second;
      };
      for (const auto &hyp : active) {
        auto extend = [&](const Edge &edge, int at) {
          if (prune_dead && !reaches_end[edge.end]) return;
          Hyp next = hyp;
          next.edge = &edge;
          next.end = edge.end;
          next.at = at + 1;
          const int token = edge.ids[at];
          next.score += logp(hyp.node, token);
          ++next.count;
          next.text += edge.text.substr(at * 3, 3);
          if (next.at == (int)edge.ids.size()) {
            next.pos = edge.end;
            next.edge = nullptr;
            next.at = 0;
          }
          if (next.pos == length && !next.edge) completed.push_back(std::move(next));
          else proposed.push_back({std::move(next), token});
        };
        if (hyp.edge) extend(*hyp.edge, hyp.at);
        else for (const auto &edge : graph[hyp.pos]) extend(edge, 0);
      }
      std::sort(proposed.begin(), proposed.end(), [](const Step &a, const Step &b) {
        if (a.hyp.score != b.hyp.score) return a.hyp.score > b.hyp.score;
        if (a.hyp.text != b.hyp.text) return a.hyp.text < b.hyp.text;
        return a.hyp.pos < b.hyp.pos;
      });
      active.clear();
      std::set<std::string> seen;
      std::map<std::pair<int, int>, int> nodes;
      std::map<int, int> progress;
      std::map<int, double> leaders;
      std::set<std::pair<int, std::string>> bucket_texts;
      for (auto &step : proposed) {
        auto &h = step.hyp;
        // At one character depth, different consumed key positions must not
        // compete for the entire beam. Pending words belong to their end bucket.
        const int bucket = h.edge ? h.end : h.pos;
        const auto surface_slot = std::make_pair(bucket, h.text);
        const bool already_counted = text_slots && bucket_texts.count(surface_slot);
        const int leader_bucket = progress_beam ? bucket : 0;
        const auto leader = leaders.find(leader_bucket);
        if (score_gap > 0 && leader != leaders.end() && h.score < leader->second - score_gap) continue;
        if (progress_beam && !already_counted && progress[bucket] >= beam) continue;
        const std::string key = h.text + ":" + std::to_string(h.pos) + ":" +
          std::to_string(h.end) + ":" + std::to_string(h.at) + ":" + (h.edge ? h.edge->text : "");
        if (!seen.insert(key).second) continue;
        auto &node_cache = reuse_prefixes ? prefix_nodes : nodes;
        auto [it, inserted] = node_cache.emplace(std::make_pair(h.node, step.token), -1);
        if (inserted) {
          it->second = lm.add(h.node, step.token);
          if (it->second >= 0) ++nodes_created;
        } else {
          ++nodes_reused;
        }
        if (it->second < 0) { ++node_overflow; continue; }
        leaders.emplace(leader_bucket, h.score);
        h.node = it->second;
        active.push_back(std::move(h));
        ++paths_kept;
        if (!already_counted) ++progress[bucket];
        if (text_slots) bucket_texts.insert(surface_slot);
        if ((int)active.size() == (progress_beam ? beam * 8 : beam)) break;
      }
    }
    if (profile) std::cerr << "lattice-profile\t" << flush_ms << '\t' << probability_ms << '\t'
                           << flush_calls << '\t' << score_calls << '\t' << score_misses << '\n';
    if (stats) std::cerr << "lattice-stats\t" << paths_kept << '\t' << nodes_created << '\t'
                         << nodes_reused << '\t' << node_overflow << '\n';
    std::sort(completed.begin(), completed.end(), [](const Hyp &a, const Hyp &b) {
      const double x = a.score / a.count, y = b.score / b.count;
      return x != y ? x > y : a.text < b.text;
    });
    std::set<std::string> seen;
    std::vector<Hyp> result;
    for (auto &hyp : completed) {
      if (seen.insert(hyp.text).second) result.push_back(std::move(hyp));
      if (result.size() == 6) break;
    }
    return result;
  }
};

int main(int argc, char **argv) {
  if (argc != 3) { std::cerr << "usage: nova-lattice MODEL BEAM < lattice.tsv\n"; return 2; }
  const int beam = std::stoi(argv[2]);
  if (beam < 1 || beam > 12) return 2;
  Decoder decoder;
  if (!decoder.load(argv[1])) return 3;
  std::string line, key;
  if (std::getenv("NOVA_LATTICE_SCORE_TEXT")) {
    while (std::getline(std::cin, line)) std::cout << line << '\t' << decoder.score_text(line) << std::endl;
    return 0;
  }
  std::vector<std::vector<Edge>> graph;
  while (std::getline(std::cin, line)) {
    std::istringstream fields(line);
    std::string kind;
    std::getline(fields, kind, '\t');
    if (kind == "begin") {
      if (!key.empty()) return 4;
      std::getline(fields, key);
      if (key.empty() || key.size() > 112 || key.find_first_not_of("abcdefghijklmnopqrstuvwxyz") != std::string::npos) return 4;
      graph.clear(); graph.resize(key.size() + 1);
    } else if (kind == "edge") {
      int start, end;
      if (!(fields >> start >> end) || key.empty()) return 4;
      if (fields.get() != '\t') return 4;
      std::string text;
      std::getline(fields, text);
      decoder.add(graph, start, end, text);
    } else if (kind == "end") {
      if (key.empty()) return 4;
      if (std::getenv("NOVA_LATTICE_DUMP_ACCEPTED")) {
        std::cout << "begin\t" << key << '\n';
        for (size_t start = 0; start < graph.size(); ++start)
          for (const auto &edge : graph[start])
            std::cout << "edge\t" << start << '\t' << edge.end << '\t' << edge.text << '\n';
        std::cout << "end\n";
        key.clear();
        continue;
      }
      const auto t0 = std::chrono::steady_clock::now();
      auto candidates = decoder.decode(graph, beam);
      const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
      std::cout << key << '\t' << ms;
      for (const auto &h : candidates) std::cout << '\t' << h.text;
      std::cout << std::endl;
      key.clear();
    } else return 4;
  }
  return key.empty() ? 0 : 4;
}
