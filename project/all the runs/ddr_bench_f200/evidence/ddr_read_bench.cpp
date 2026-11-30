// E1 - DDR read benchmark for the K-means study.
//
// Reads the same bytes the K-means kernel reads: N points of 256 bits
// (32 B), L times, through one 256-bit m_axi bundle (gmem0) with HLS default
// burst settings, the same settings the frozen K-means kernel uses.
// No distance math. A wrapping 32-bit lane sum is returned as a checksum so
// the reads cannot be optimised away, and the host checks it.
//
// One build, three read modes chosen at run time (scalar `mode`):
//   0  exact K-means loader replica: VOLATILE pointer, 1,024-point BRAM
//      batches, producer/consumer dataflow through stream_of_blocks<.,2>.
//   1  same batched dataflow, NON-volatile pointer (bursts allowed).
//   2  NON-volatile pointer, one flat streaming loop over all N points per
//      iteration (no batches, no BRAM): best-case sequential read.
// Mode 0 vs 1 isolates the volatile qualifier; 1 vs 2 isolates batching.
// Both pointers are bound to the same DRAM buffer by the host.
#include <ap_int.h>
#include <hls_streamofblocks.h>

#ifndef BENCH_BUFFER_POINTS
#define BENCH_BUFFER_POINTS 1024
#endif
#define BENCH_MAX_POINTS 8192

typedef ap_uint<256> word_t;
typedef word_t bench_block[BENCH_BUFFER_POINTS];
typedef ap_uint<32> lane_t;

// Adds the eight 32-bit lanes of one word into eight accumulators.
// Independent lane adders keep II=1 at 300 MHz (no long carry chain).
static void accumulate(lane_t acc[8], word_t w) {
    #pragma HLS inline
    for (int l = 0; l < 8; ++l) {
        #pragma HLS unroll
        acc[l] += (lane_t)w.range(32 * l + 31, 32 * l);
    }
}

static lane_t fold(const lane_t acc[8]) {
    #pragma HLS inline
    lane_t s = 0;
    for (int l = 0; l < 8; ++l) {
        #pragma HLS unroll
        s += acc[l] ^ (lane_t)(l * 0x9E3779B1u);
    }
    return s;
}

// ---- modes 0 and 1: batched dataflow, identical to produce_batches ----
template <typename PTR>
static void load_batch(word_t dest[BENCH_BUFFER_POINTS], PTR data, unsigned offset, unsigned count) {
    #pragma HLS inline off
    load_batch: for (unsigned i = 0; i < count; ++i) {
        #pragma HLS pipeline II=1
        #pragma HLS loop_tripcount min=1 max=BENCH_BUFFER_POINTS
        dest[i] = data[offset + i];
    }
}

template <typename PTR>
static void produce(PTR data, unsigned total, hls::stream_of_blocks<bench_block, 2> &ch) {
    #pragma HLS inline off
    for (unsigned offset = 0; offset < total; offset += BENCH_BUFFER_POINTS) {
        #pragma HLS loop_tripcount min=1 max=BENCH_MAX_POINTS/BENCH_BUFFER_POINTS
        hls::write_lock<bench_block> lock(ch);
        bench_block &b = lock;
        load_batch(b, data, offset, total - offset < BENCH_BUFFER_POINTS ? total - offset : BENCH_BUFFER_POINTS);
    }
}

static void consume(unsigned total, hls::stream_of_blocks<bench_block, 2> &ch, lane_t &sum) {
    #pragma HLS inline off
    lane_t acc[8];
    #pragma HLS array_partition variable=acc complete
    for (int l = 0; l < 8; ++l) acc[l] = 0;
    for (unsigned offset = 0; offset < total; offset += BENCH_BUFFER_POINTS) {
        #pragma HLS loop_tripcount min=1 max=BENCH_MAX_POINTS/BENCH_BUFFER_POINTS
        hls::read_lock<bench_block> lock(ch);
        bench_block &b = lock;
        unsigned count = total - offset < BENCH_BUFFER_POINTS ? total - offset : BENCH_BUFFER_POINTS;
        sum_batch: for (unsigned i = 0; i < count; ++i) {
            #pragma HLS pipeline II=1
            #pragma HLS loop_tripcount min=1 max=BENCH_BUFFER_POINTS
            accumulate(acc, b[i]);
        }
    }
    sum = fold(acc);
}

template <typename PTR>
static void batched_iteration(PTR data, unsigned total, lane_t &sum) {
    #pragma HLS inline off
    #pragma HLS dataflow
    hls::stream_of_blocks<bench_block, 2> ch;
    produce(data, total, ch);
    consume(total, ch, sum);
}

// ---- mode 2: flat stream ----
static void flat_iteration(const word_t *data, unsigned total, lane_t &sum) {
    #pragma HLS inline off
    lane_t acc[8];
    #pragma HLS array_partition variable=acc complete
    for (int l = 0; l < 8; ++l) acc[l] = 0;
    flat_read: for (unsigned i = 0; i < total; ++i) {
        #pragma HLS pipeline II=1
        #pragma HLS loop_tripcount min=1 max=BENCH_MAX_POINTS
        accumulate(acc, data[i]);
    }
    sum = fold(acc);
}

extern "C" void ddr_read_bench(volatile word_t *data_v, const word_t *data_b,
                               unsigned int n_points, unsigned int iterations,
                               unsigned int mode, ap_uint<64> *checksum_out) {
    #pragma HLS interface m_axi port=data_v offset=slave bundle=gmem0 depth=BENCH_MAX_POINTS
    #pragma HLS interface m_axi port=data_b offset=slave bundle=gmem0 depth=BENCH_MAX_POINTS
    #pragma HLS interface m_axi port=checksum_out offset=slave bundle=gmem0 depth=1
    #pragma HLS interface s_axilite port=data_v bundle=control
    #pragma HLS interface s_axilite port=data_b bundle=control
    #pragma HLS interface s_axilite port=n_points bundle=control
    #pragma HLS interface s_axilite port=iterations bundle=control
    #pragma HLS interface s_axilite port=mode bundle=control
    #pragma HLS interface s_axilite port=checksum_out bundle=control
    #pragma HLS interface s_axilite port=return bundle=control
    if (n_points == 0 || n_points > BENCH_MAX_POINTS) return;
    ap_uint<64> total = 0;
    iter: for (unsigned it = 0; it < iterations; ++it) {
        #pragma HLS loop_tripcount min=1 max=1000
        lane_t s = 0;
        if (mode == 0)      batched_iteration<volatile word_t *>(data_v, n_points, s);
        else if (mode == 1) batched_iteration<const word_t *>(data_b, n_points, s);
        else                flat_iteration(data_b, n_points, s);
        // Mix the iteration index so identical passes do not cancel.
        total = (total << 1 | total >> 63) + (ap_uint<64>)s + it;
    }
    *checksum_out = total;
}
