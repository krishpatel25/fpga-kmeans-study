// C-sim testbench: every mode must reproduce the CPU checksum.
#include <cstdio>
#include <cstring>
#include <ap_int.h>
#include "../host/bench_reference.h"

extern "C" void ddr_read_bench(volatile ap_uint<256> *data_v, const ap_uint<256> *data_b,
                               unsigned int n_points, unsigned int iterations,
                               unsigned int mode, ap_uint<64> *checksum_out);

int main() {
    const std::vector<uint32_t> words = make_words();
    static ap_uint<256> mem[N_POINTS];
    for (unsigned p = 0; p < N_POINTS; ++p)
        for (int l = 0; l < 8; ++l) mem[p].range(32 * l + 31, 32 * l) = words[p * 8 + l];
    int failures = 0;
    for (unsigned iters : {1u, 3u}) {
        const uint64_t expected = reference_checksum(words, iters);
        for (unsigned mode = 0; mode < 3; ++mode) {
            ap_uint<64> got = 0;
            ddr_read_bench(mem, mem, N_POINTS, iters, mode, &got);
            bool ok = (uint64_t)got == expected;
            failures += !ok;
            std::printf("mode %u iterations %u: %s (got %016llx expected %016llx)\n", mode, iters,
                        ok ? "ok" : "MISMATCH", (unsigned long long)(uint64_t)got, (unsigned long long)expected);
        }
    }
    // Guard: an out-of-range size must leave the output untouched.
    ap_uint<64> untouched = 0xABCD;
    ddr_read_bench(mem, mem, 0, 1, 0, &untouched);
    if (untouched != 0xABCD) { std::printf("size guard FAILED\n"); ++failures; }
    std::printf("%s: %d failures\n", failures ? "CSIM FAILED" : "CSIM PASSED", failures);
    return failures ? 1 : 0;
}
