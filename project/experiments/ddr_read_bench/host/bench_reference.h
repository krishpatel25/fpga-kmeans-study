// Shared by the host and the C-sim testbench: data generator and the CPU
// model of the kernel checksum (wrapping 32-bit lanes, 64-bit rotate-add).
#ifndef BENCH_REFERENCE_H
#define BENCH_REFERENCE_H
#include <cstdint>
#include <vector>

static const unsigned N_POINTS = 8192;   // Pendigits workload size
static const unsigned WORD_BYTES = 32;   // one 256-bit point

// Deterministic data; content does not affect bandwidth.
static std::vector<uint32_t> make_words() {
    std::vector<uint32_t> words(N_POINTS * 8);
    uint32_t x = 0x12345678u;
    for (auto &w : words) { x = x * 1664525u + 1013904223u; w = x; }
    return words;
}

static uint64_t reference_checksum(const std::vector<uint32_t> &words, unsigned iterations) {
    uint32_t acc[8] = {0};
    for (unsigned p = 0; p < N_POINTS; ++p)
        for (int l = 0; l < 8; ++l) acc[l] += words[p * 8 + l];
    uint32_t s = 0;
    for (int l = 0; l < 8; ++l) s += acc[l] ^ (uint32_t)(l * 0x9E3779B1u);
    uint64_t total = 0;
    for (unsigned it = 0; it < iterations; ++it)
        total = ((total << 1) | (total >> 63)) + (uint64_t)s + it;
    return total;
}
#endif
