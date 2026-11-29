/*
 * C-SIMULATION TESTBENCH -- not the ARM host and not a performance benchmark.
 * prepare inputs -> independent integer reference -> HLS C kernel -> compare.
 *
 * The reference processes the complete point list without batches. Comparing
 * against it checks that batch boundaries do not change Lloyd's algorithm.
 * Test sizes straddle BUFFER_POINTS and P_POINT boundaries to expose skipped
 * points, stale reads, lost partial sums, and premature centroid updates.
 * Each test calls the same kernel again, checking that static state is reset.
 */
#include "lloyds_algorithm.h"
#include "lloyds_algorithm_util.h"
#include <climits>
#include <cstdio>
#include "../kmeans_host/reference.h"

static data_type points[N], initial[K], output[K];
static coord_type_ext distortion[K];
static int ref_points[N][D], ref_centers[K][D];
static long long ref_distortion[K];

// Generate deterministic points; crowded=true also exercises empty clusters.
static void prepare_inputs(int count, bool crowded) {
    for (int c = 0; c < K; c++) {
        for (int d = 0; d < D; d++) {
            ref_centers[c][d] = c * 256 + d * 2;
            set_coord_type_vector_item(&initial[c].value, ref_centers[c][d], d);
        }
    }
    for (int i = 0; i < count; i++) {
        for (int d = 0; d < D; d++) {
            int c = crowded ? 0 : i % K;
            int jitter = ((i / K + d) % 3 - 1) * 16;
            ref_points[i][d] = c * 256 + d * 2 + jitter;
            set_coord_type_vector_item(&points[i].value, ref_points[i][d], d);
        }
    }
}

// Independent CPU reference with the same rounding and iteration count.
static void reference_kmeans(int count) {
    for (int iter = 0; iter < L; iter++) {
        long long sums[K][D] = {};
        int counts[K] = {};
        for (int c = 0; c < K; c++) ref_distortion[c] = 0;
        for (int i = 0; i < count; i++) {
            long long best = LLONG_MAX;
            int winner = 0;
            for (int c = 0; c < K; c++) {
                long long distance = 0;
                for (int d = 0; d < D; d++) {
                    long long diff = ref_points[i][d] - ref_centers[c][d];
                    distance += (diff * diff) >> MUL_FRACTIONAL_BITS;
                }
                if (distance < best) {
                    best = distance;
                    winner = c;
                }
            }
            counts[winner]++;
            ref_distortion[winner] += best;
            for (int d = 0; d < D; d++) sums[winner][d] += ref_points[i][d];
        }
        for (int c = 0; c < K; c++) {
            for (int d = 0; d < D; d++) {
                ref_centers[c][d] = int(sums[c][d] / (counts[c] ? counts[c] : 1));
            }
        }
    }
}

static int check_results() {
    int errors = 0;
    for (int c = 0; c < K; c++) {
        for (int d = 0; d < D; d++) {
            int got = get_coord_type_vector_item(output[c].value, d).to_int();
            if (got != ref_centers[c][d]) {
                if (errors < 8) {
                    std::printf("Mismatch c=%d d=%d got=%d expected=%d\n",
                                c, d, got, ref_centers[c][d]);
                }
                errors++;
            }
        }
        if (distortion[c].to_int64() != ref_distortion[c]) {
            std::printf("Distortion mismatch c=%d\n", c);
            errors++;
        }
    }
    return errors;
}

static int run_case(int count, bool crowded) {
    prepare_inputs(count, crowded);
    if (count == N && !crowded) {
        auto file_points = read_coordinates(KMEANS_DATA_DIR "/points.csv", N);
        auto file_centers = read_coordinates(KMEANS_DATA_DIR "/initial_centers.csv", K);
        for (int i=0; i<N; ++i) for (int d=0; d<D; ++d) {
            ref_points[i][d] = file_points[i*D+d];
            set_coord_type_vector_item(&points[i].value, ref_points[i][d], d);
        }
        for (int c=0; c<K; ++c) for (int d=0; d<D; ++d) {
            ref_centers[c][d] = file_centers[c*D+d];
            set_coord_type_vector_item(&initial[c].value, ref_centers[c][d], d);
        }
        std::printf("Loaded full workload from " KMEANS_DATA_DIR "\n");
    }
    reference_kmeans(count);
    // Upstream API takes last indices, not counts.
    lloyds_algorithm_top(points, initial, count - 1, K - 1, distortion, output);
    int errors = check_results();
    std::printf("case points=%d crowded=%d: %s (%d mismatches)\n",
                count, crowded, errors ? "FAIL" : "PASS", errors);
    return errors;
}

int main() {

    std::printf("\nK-means baseline: N=%d, K=%d, D=%d, iterations=%d, point lanes=%d\n",
                N, K, D, L, P);
    std::printf("Fixed-point coordinates: %d bits; parameterized datapath\n",
                COORD_BITWIDTH);
    std::printf("C simulation: checking outputs, not measuring FPGA runtime\n\n");
    std::printf("P_POINT=%d P_CENTROID=%d P_DIMENSION=%d\n", P_POINT, P_CENTROID, P_DIMENSION);
    std::printf("BRAM batch capacity=%d points; full dataset read each iteration\n", BUFFER_POINTS);
    int errors = run_case(1, true);
    if (BUFFER_POINTS > 1) errors += run_case(BUFFER_POINTS - 1, false);
    errors += run_case(BUFFER_POINTS, true);
    if (BUFFER_POINTS < N) errors += run_case(BUFFER_POINTS + 1, false);
    if (2 * BUFFER_POINTS + 1 <= N) errors += run_case(2 * BUFFER_POINTS + 1, true);
    errors += run_case(17, true);
    errors += run_case(19, false);
    errors += run_case(16, false);
    errors += run_case(N, false);
    errors += run_case(32, true);
    std::printf("%s\n", errors ? "TEST FAILED" : "TEST PASSED");
    return errors ? 1 : 0;
}
