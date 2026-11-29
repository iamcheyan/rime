// Offline diagnostic scorer for azooKey/llama.cpp 88b97a47.
#include "llama.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

static std::vector<llama_token> tokenize(const llama_vocab *v, const std::string &s) {
    std::vector<llama_token> ids(s.size() + 8);
    const int n = llama_tokenize(v, s.data(), s.size(), ids.data(), ids.size(), false, true);
    if (n <= 0) throw std::runtime_error("invalid tokenization");
    ids.resize(n);
    return ids;
}

static double logp(const float *logits, int size, llama_token token) {
    if (!logits || token < 0 || token >= size) throw std::runtime_error("missing logits");
    const float peak = *std::max_element(logits, logits + size);
    double total = 0;
    for (int i = 0; i < size; ++i) total += std::exp(double(logits[i] - peak));
    return double(logits[token] - peak) - std::log(total);
}

int main(int argc, char **argv) try {
    if (argc != 2) throw std::runtime_error("usage: zenz_rank MODEL.gguf");
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(llama_model_load_from_file(argv[1], mp), llama_model_free);
    if (!model) throw std::runtime_error("model load failed");
    auto cp = llama_context_default_params();
    cp.n_ctx = cp.n_batch = cp.n_ubatch = 512;
    cp.n_threads = cp.n_threads_batch = 2;
    std::unique_ptr<llama_context, decltype(&llama_free)> ctx(llama_init_from_model(model.get(), cp), llama_free);
    if (!ctx) throw std::runtime_error("context initialization failed");
    const auto *vocab = llama_model_get_vocab(model.get());
    const int size = llama_vocab_n_tokens(vocab);
    const auto eos = llama_vocab_eos(vocab);
    std::cout << "ready\n";
    std::string reading, text;
    int count;
    while (std::cin >> std::quoted(reading) >> count) {
        if (count < 1 || count > 32) throw std::runtime_error("invalid count");
        const auto start = std::chrono::steady_clock::now();
        auto prompt = tokenize(vocab, "\uEE00" + reading + "\uEE01");
        if (prompt.size() >= cp.n_ctx) throw std::runtime_error("reading too long");
        llama_kv_cache_clear(ctx.get());
        if (llama_decode(ctx.get(), llama_batch_get_one(prompt.data(), prompt.size()))) throw std::runtime_error("prompt decode failed");
        const float *head = llama_get_logits_ith(ctx.get(), -1);
        if (!head) throw std::runtime_error("missing prompt logits");
        const std::vector<float> prompt_logits(head, head + size);
        std::vector<double> scores;
        auto batch = llama_batch_init(cp.n_batch, 0, 1);
        for (int j = 0; j < count; ++j) {
            if (!(std::cin >> std::quoted(text))) throw std::runtime_error("missing candidate");
            auto ids = tokenize(vocab, text);
            if (prompt.size() + ids.size() > cp.n_ctx) throw std::runtime_error("candidate too long");
            if (!llama_kv_cache_seq_rm(ctx.get(), 0, prompt.size(), -1)) throw std::runtime_error("cache trim failed");
            batch.n_tokens = ids.size();
            for (size_t i = 0; i < ids.size(); ++i) {
                batch.token[i] = ids[i]; batch.pos[i] = prompt.size() + i;
                batch.n_seq_id[i] = 1; batch.seq_id[i][0] = 0; batch.logits[i] = 1;
            }
            if (llama_decode(ctx.get(), batch)) throw std::runtime_error("candidate decode failed");
            double score = logp(prompt_logits.data(), size, ids[0]);
            for (size_t i = 0; i < ids.size(); ++i)
                score += logp(llama_get_logits_ith(ctx.get(), i), size, i + 1 < ids.size() ? ids[i + 1] : eos);
            scores.push_back(score);
        }
        llama_batch_free(batch);
        std::cout << std::setprecision(10) << std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        for (double score : scores) std::cout << '\t' << score;
        std::cout << '\n';
    }
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
