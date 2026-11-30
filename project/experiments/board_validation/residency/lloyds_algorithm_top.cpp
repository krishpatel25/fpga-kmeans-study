#include <hls_streamofblocks.h>
/**********************************************************************
 * K-means parameterized baseline, derived from Felix Winterstein's
 * Vivado-KMeans. Original BSD source/license retained under reference/.
 **********************************************************************/
/*
 * READ THIS FILE FROM THE BOTTOM UP:
 * lloyds_algorithm_top() is the controller; the functions above it are stages.
 *
 * SYSTEM VIEW (same host -> DRAM -> local buffers pattern as Lab 3)
 *
 * ARM host main.cpp                   FPGA kernel (this file)
 * +-------------------+               +-----------------------------------+
 * | Read CSV points   |               | Initial centers -> local copies  |
 * | Write DRAM input  | -- AXI ------>|                                   |
 * | Launch kernel     |               | Repeat L iterations:              |
 * +-------------------+               |   reset partial sums/counts       |
 *                                     |   for each DRAM batch:            |
 * DRAM: all N points                  |     load_point_batch()             |
 * +-------------------+               |             |                     |
 * | 0 ... N-1         | -- AXI ------>|   BRAM: BUFFER_POINTS points       |
 * +-------------------+               |             |                     |
 *                                     |   process_point_group()           |
 *                                     |             |                     |
 *                                     |   shared centroid groups          |
 *                                     |             |                     |
 *                                     |   shared dimension groups         |
 *                                     |             |                     |
 *                                     |   lane-private accumulation       |
 *                                     |   after ALL batches:              |
 *                                     |     update_centres()              |
 *                                     +------------------+----------------+
 *                                                        |
 * Host checks results <--- DRAM output <--- final centers + distortion
 *
 * The group controller now shares sequential centroid/dimension loops across
 * point lanes, with parallel lane arithmetic inside those loops. The older
 * single-point helpers below remain as a readable math reference; the active
 * process_point_group implements the equivalent operations across all lanes.
 * DATAFLOW: one producer fills the next block while one consumer processes this block.
 *
 * IMPORTANT INVARIANTS:
 * 1. Centers do not change while processing batches within one iteration.
 * 2. Partial sums survive batch boundaries; reset only once per iteration.
 * 3. Each point contributes exactly once per iteration, including tail batches.
 * 4. P_POINT changes compute lanes, BUFFER_POINTS changes local capacity.
 * 5. Local arrays are hardware storage, not new heap allocations per call.
 */
#include "lloyds_algorithm.h"
#include "lloyds_algorithm_util.h"

// Two batch slots form the ping-pong channel. The complete dataset stays in external DRAM.
typedef data_type point_block[BUFFER_POINTS];
static const unsigned RESIDENT = N / 4;
static_assert(RESIDENT % BUFFER_POINTS == 0, "Use whole resident blocks");
static data_type resident_points[RESIDENT];
// Each entry is a packed D*16-bit point (256 bits at D=16).
// At BUFFER_POINTS=1024 each slot holds 32 KiB of packed points.
// A block is released after its last point group has been consumed.
// Replicas avoid read-port contention between independent point lanes.
static coord_type centers[P_POINT][K][D];
// [lane][cluster][coordinate]: never let two point lanes write the same sum.
// Example: lanes 0 and 1 both choose cluster 3 -> they update [0][3] and [1][3].
// update_centres later adds those contributions together.
static coord_type_ext partial_sums[P_POINT][K][D];
static unsigned int partial_counts[P_POINT][K];
static coord_type_ext partial_distortion[P_POINT][K];

/* DIMENSION STAGE: one point, one center, one squared distance.
 * D=16, P_DIMENSION=4:
 *   group 0: dimensions 0..3   -> four subtract/square units -> partial sum
 *   group 1: dimensions 4..7   -> reuse the same units
 *   group 2: dimensions 8..11
 *   group 3: dimensions 12..15 -> final distance
 * The hardware amount follows P_DIMENSION, not the number of loop iterations.
 * fi_mul retains the starter's fixed-point product scaling (right shift by 6).
 * No square root: it would not change which squared distance is smallest.
 */
static coord_type_ext compute_dimension_distance(const coord_type point[D],
                                                 const coord_type center[D]) {
    // INLINE exposes the arithmetic to the caller so unrolled centroid/point
    // lanes can have their own distance engines; it does not itself add lanes.
    #pragma HLS inline
    coord_type_ext total = 0;
    dimension_groups: for (int base=0; base<D; base+=P_DIMENSION) {
        // Request a new coordinate group each cycle where dependencies/ports
        // permit. II=1 is a scheduling request, not a guaranteed measured rate.
        #pragma HLS pipeline II=1
        coord_type_ext terms[P_DIMENSION];
        #pragma HLS array_partition variable=terms complete
        dimension_lanes: for (int lane=0; lane<P_DIMENSION; ++lane) {
            #pragma HLS unroll
            coord_type_ext delta = coord_type_ext(point[base+lane]) - coord_type_ext(center[base+lane]);
            terms[lane] = fi_mul(delta, delta);
        }
        // Combine P_DIMENSION terms in log2(P_DIMENSION) reduction levels.
        // With one dimension lane there is nothing to reduce.
        for (int stride=1; stride<P_DIMENSION; stride*=2) {
            #pragma HLS unroll
            for (int lane=0; lane<P_DIMENSION; lane+=2*stride) {
                #pragma HLS unroll
                terms[lane] += terms[lane+stride];
            }
        }
        total += terms[0];
    }
    return total;
}

/* CENTROID STAGE: broadcast the same point to P_CENTROID distance engines.
 * Example with K=8, P_CENTROID=2: compare centers (0,1), then (2,3), etc.
 * Different point lanes read different center replicas, so they do not compete
 * for the same physical center-memory read ports.
 * Keep the best across ALL groups, not merely the winner of the final group.
 * Strict '<' preserves the lowest-index winner when two centers tie.
 */
static void compare_centroids(const coord_type point[D], int point_lane, unsigned int k,
                              unsigned int &winner, coord_type_ext &best) {
    #pragma HLS inline
    winner=0;
    best=MAX_FIXED_POINT_VAL_EXT;
    centroid_groups: for (int base=0; base<K; base+=P_CENTROID) {
        coord_type_ext distances[P_CENTROID];
        #pragma HLS array_partition variable=distances complete
        centroid_lanes: for (int lane=0; lane<P_CENTROID; ++lane) {
            #pragma HLS unroll
            int c=base+lane;
            distances[lane] = c<=k ? compute_dimension_distance(point, centers[point_lane][c])
                                   : coord_type_ext(MAX_FIXED_POINT_VAL_EXT);
        }
        // Ascending comparison order preserves the sequential reference's ties.
        for (int lane=0; lane<P_CENTROID; ++lane) {
            #pragma HLS unroll
            if (base+lane<=k && distances[lane]<best) {
                best=distances[lane]; winner=base+lane;
            }
        }
    }
}

/* ACCUMULATION STAGE: remember results, but do NOT move any center yet.
 * For the assigned cluster: sum += point, count += 1, distortion += distance.
 * distortion is the sum of assigned squared distances in the last assignment
 * pass, before that pass's center update; it is not recomputed at final centers.
 * Private lane storage avoids write collisions without dropping contributions.
 * Coordinate updates are banked and grouped by P_DIMENSION as well.
 */
static void accumulate_point_partials(const coord_type point[D], int lane,
                                      unsigned int winner, coord_type_ext distance) {
    #pragma HLS inline
    for (int base=0; base<D; base+=P_DIMENSION) {
        #pragma HLS pipeline II=1
        for (int d=0; d<P_DIMENSION; ++d) {
            #pragma HLS unroll
            partial_sums[lane][winner][base+d] += point[base+d];
        }
    }
    partial_counts[lane][winner]++;
    partial_distortion[lane][winner] += distance;
}

// DATA MOVEMENT STAGE (analogous to Lab 3's LoadImages/LoadWeights loops).
// offset indexes the complete DRAM dataset; i indexes the reusable BRAM batch.
// Last batch may contain fewer than BUFFER_POINTS points. Copy only valid ones.
// Contiguous DRAM reads into the bounded BRAM buffer. Called every batch,
// every iteration; separate producers and consumers overlap successive batches.
static void load_point_batch(data_type dest[BUFFER_POINTS], volatile data_type *data, unsigned int offset,
                             unsigned int batch_count) {
    #pragma HLS inline off
    load_batch: for (unsigned int i=0; i<batch_count; ++i) {
        #pragma HLS pipeline II=1
        #pragma HLS loop_tripcount min=1 max=BUFFER_POINTS
        dest[i]=data[offset+i];
    }
}

/* POINT STAGE: P_POINT independent assignments at the same time.
 * Example P_POINT=2:
 *   BRAM point 0 -> lane 0 -> centroid comparisons -> lane-0 partials
 *   BRAM point 1 -> lane 1 -> centroid comparisons -> lane-1 partials
 * These are different points; centroid parallelism instead compares ONE point
 * against multiple centers. The tail guard prevents reading stale buffer slots.
 */
/* Process point lanes in lockstep: the sequential centroid/dimension groups
 * surround the unrolled lane arithmetic. This avoids duplicating complete
 * nested loop controllers beneath the point-lane unroll.
 * Each lane still has private best-distance and cluster accumulation state.
 * No false-dependence directive is used: real sum dependencies are preserved.
 */
static void process_point_group(const data_type batch[BUFFER_POINTS], unsigned int first, unsigned int batch_count, unsigned int k) {
    #pragma HLS inline
    coord_type points[P_POINT][D];
    unsigned int winner[P_POINT];
    coord_type_ext best[P_POINT];
    bool valid[P_POINT];
    #pragma HLS array_partition variable=points complete dim=0
    #pragma HLS array_partition variable=winner complete
    #pragma HLS array_partition variable=best complete
    #pragma HLS array_partition variable=valid complete
    unpack_lanes: for (int p=0; p<P_POINT; ++p) {
        #pragma HLS unroll
        valid[p] = first+p < batch_count;
        data_type packed;
        packed.value=0;
        if (valid[p]) packed=batch[first+p];
        for (int d=0; d<D; ++d) {
            #pragma HLS unroll
            points[p][d]=get_coord_type_vector_item(packed.value,d);
        }
        winner[p]=0;
        best[p]=MAX_FIXED_POINT_VAL_EXT;
    }
    shared_centroid_groups: for (int cbase=0; cbase<K; cbase+=P_CENTROID) {
        // Keep successive centroid groups on the same physical lanes.
        #pragma HLS unroll factor=1
        coord_type_ext distances[P_POINT][P_CENTROID];
        #pragma HLS array_partition variable=distances complete dim=0
        for (int p=0; p<P_POINT; ++p) {
            #pragma HLS unroll
            for (int c=0; c<P_CENTROID; ++c) {
                #pragma HLS unroll
                distances[p][c]=0;
            }
        }
        shared_dimension_groups: for (int base=0; base<D; base+=P_DIMENSION) {
            #pragma HLS pipeline II=1
            distance_point_lanes: for (int p=0; p<P_POINT; ++p) {
                #pragma HLS unroll
                distance_centroid_lanes: for (int c=0; c<P_CENTROID; ++c) {
                    #pragma HLS unroll
                    coord_type_ext terms[P_DIMENSION];
                    #pragma HLS array_partition variable=terms complete
                    for (int d=0; d<P_DIMENSION; ++d) {
                        #pragma HLS unroll
                        coord_type_ext delta=coord_type_ext(points[p][base+d])-coord_type_ext(centers[p][cbase+c][base+d]);
                        terms[d]=fi_mul(delta,delta);
                    }
                    for (int stride=1; stride<P_DIMENSION; stride*=2) {
                        #pragma HLS unroll
                        for (int d=0; d<P_DIMENSION; d+=2*stride) {
                            #pragma HLS unroll
                            terms[d]+=terms[d+stride];
                        }
                    }
                    distances[p][c]+=terms[0];
                }
            }
        }
        // Same ascending comparison order and strict tie rule as the baseline.
        for (int p=0; p<P_POINT; ++p) {
            #pragma HLS unroll
            for (int c=0; c<P_CENTROID; ++c) {
                #pragma HLS unroll
                if (valid[p] && cbase+c<=k && distances[p][c]<best[p]) {
                    best[p]=distances[p][c];
                    winner[p]=cbase+c;
                }
            }
        }
    }
    // All valid lanes update their PRIVATE coordinate banks in the same group.
    shared_accumulate_dimensions: for (int base=0; base<D; base+=P_DIMENSION) {
        #pragma HLS pipeline II=1
        for (int p=0; p<P_POINT; ++p) {
            #pragma HLS unroll
            for (int d=0; d<P_DIMENSION; ++d) {
                #pragma HLS unroll
                if (valid[p]) partial_sums[p][winner[p]][base+d]+=points[p][base+d];
            }
        }
    }
    for (int p=0; p<P_POINT; ++p) {
        #pragma HLS unroll
        if (valid[p]) {
            partial_counts[p][winner[p]]++;
            partial_distortion[p][winner[p]]+=best[p];
        }
    }
}

// Called once at the start of each iteration, NEVER at the start of a batch.
// Static arrays retain values, so explicit reset is required even across calls.
static void reset_partials() {
    #pragma HLS inline
    for (int c=0; c<K; ++c) {
        for (int d=0; d<D; ++d) {
            #pragma HLS pipeline II=1
            for (int lane=0; lane<P_POINT; ++lane) {
                #pragma HLS unroll
                partial_sums[lane][c][d]=0;
            }
        }
        for (int lane=0; lane<P_POINT; ++lane) {
            #pragma HLS unroll
            partial_counts[lane][c]=0;
            partial_distortion[lane][c]=0;
        }
    }
}

/* UPDATE STAGE: a global boundary after all input batches have contributed.
 * For every cluster, merge counts/sums from all P_POINT lanes. Each new center
 * coordinate is total_sum / total_count, using integer division toward zero.
 * Empty cluster -> zero center, preserving the existing reference policy.
 * Write the new center to EVERY lane replica for the next iteration.
 * This shared coordinate-update loop avoids replicating D expensive dividers.
 */
static void update_centres(unsigned int k, data_type output[K], coord_type_ext distortion[K]) {
    #pragma HLS inline
    for (unsigned int c=0; c<=k; ++c) {
        #pragma HLS pipeline off
        #pragma HLS loop_tripcount min=1 max=K
        unsigned int count=0;
        coord_type_ext cost=0;
        for (int lane=0; lane<P_POINT; ++lane) {
            #pragma HLS unroll
            count+=partial_counts[lane][c];
            cost+=partial_distortion[lane][c];
        }
        distortion[c]=cost;
        data_type packed;
        packed.value=0;
        for (int d=0; d<D; ++d) {
            #pragma HLS pipeline II=1
            #pragma HLS unroll factor=1
            coord_type_ext sum=0;
            for (int lane=0; lane<P_POINT; ++lane) {
                #pragma HLS unroll
                sum+=partial_sums[lane][c][d];
            }
            coord_type mean=count ? coord_type(sum / coord_type_ext(count)) : coord_type(0);
            set_coord_type_vector_item(&packed.value,mean,d);
            for (int lane=0; lane<P_POINT; ++lane) {
                #pragma HLS unroll
                centers[lane][c][d]=mean;
            }
        }
        output[c]=packed;
    }
}

// Distinct banks allow a DDR burst and a group computation to run concurrently.
static void compute_batch(const data_type batch[BUFFER_POINTS], unsigned count, unsigned k) {
    #pragma HLS inline off
    point_groups: for (unsigned first=0; first<count; first+=P_POINT) {
        #pragma HLS loop_tripcount min=1 max=(BUFFER_POINTS+P_POINT-1)/P_POINT
        process_point_group(batch,first,count,k);
    }
}
static void produce_batches(volatile data_type *data, unsigned total,
                            hls::stream_of_blocks<point_block,2>& channel) {
    #pragma HLS inline off
    for (unsigned offset=0; offset<total; offset+=BUFFER_POINTS) {
        #pragma HLS loop_tripcount min=1 max=(N+BUFFER_POINTS-1)/BUFFER_POINTS
        hls::write_lock<point_block> lock(channel);
        point_block &batch=lock;
        unsigned count = total-offset < BUFFER_POINTS ? total-offset : BUFFER_POINTS;
        if (offset < RESIDENT) {
            copy_cached: for (unsigned i=0; i<count; ++i) {
                #pragma HLS pipeline II=1
                #pragma HLS loop_tripcount min=1 max=BUFFER_POINTS
                batch[i] = resident_points[offset+i];
            }
        } else {
            load_point_batch(batch,data,offset,count);
        }
    }
}
static void consume_batches(unsigned total, unsigned k, hls::stream_of_blocks<point_block,2>& channel) {
    #pragma HLS inline off
    for (unsigned offset=0; offset<total; offset+=BUFFER_POINTS) {
        #pragma HLS loop_tripcount min=1 max=(N+BUFFER_POINTS-1)/BUFFER_POINTS
        hls::read_lock<point_block> lock(channel);
        point_block &batch=lock;
        compute_batch(batch,total-offset<BUFFER_POINTS ? total-offset : BUFFER_POINTS,k);
    }
}
static void process_iteration(volatile data_type *data,unsigned total,unsigned k) {
    #pragma HLS inline off
    #pragma HLS dataflow
    hls::stream_of_blocks<point_block,2> channel;
    produce_batches(data,total,channel);
    consume_batches(total,k,channel);
}

/* TOP-LEVEL KERNEL: the ARM host launches this function once.
 * 'extern C' gives Vitis/XRT the stable kernel name, without C++ name mangling.
 * n and k are LAST VALID INDICES: host passes N-1 and K-1, not N and K.
 * The pointer arguments refer to device DRAM buffers allocated by OpenCL.
 */
extern "C" void lloyds_algorithm_top(volatile data_type *data, volatile data_type *cntr_pos_init,
                                     unsigned int n, unsigned int k,
                                     volatile coord_type_ext *distortion_out,
                                     volatile data_type *clusters_out) {
    // M_AXI: FPGA initiates reads/writes to external DRAM through gmem0.
    // All four pointers share one AXI master; concurrent requests can contend.
    #pragma HLS interface m_axi port=data offset=slave bundle=gmem0 depth=N
    #pragma HLS interface m_axi port=cntr_pos_init offset=slave bundle=gmem0 depth=K
    #pragma HLS interface m_axi port=distortion_out offset=slave bundle=gmem0 depth=K
    #pragma HLS interface m_axi port=clusters_out offset=slave bundle=gmem0 depth=K
    // S_AXILITE: host supplies buffer addresses/scalars and starts the kernel.
    // This control bus carries arguments, not the full dataset's point values.
    #pragma HLS interface s_axilite port=data bundle=control
    #pragma HLS interface s_axilite port=cntr_pos_init bundle=control
    #pragma HLS interface s_axilite port=distortion_out bundle=control
    #pragma HLS interface s_axilite port=clusters_out bundle=control
    #pragma HLS interface s_axilite port=n bundle=control
    #pragma HLS interface s_axilite port=k bundle=control
    #pragma HLS interface s_axilite port=return bundle=control
    // Storage directives make the memory match the requested parallelism.
    // AGGREGATE packs a point into one word; BIND_STORAGE requests BRAM.
    // Cyclic factor P_POINT maps point i to bank i % P_POINT.
    // [point lane][centroid][coordinate]: replicate across point lanes,
    // bank centroid indices by P_CENTROID and coordinates by P_DIMENSION.
    #pragma HLS array_partition variable=centers complete dim=1
    #pragma HLS array_partition variable=centers cyclic factor=P_CENTROID dim=2
    #pragma HLS array_partition variable=centers cyclic factor=P_DIMENSION dim=3
    // Separate writers by lane; bank coordinates for parallel sum updates.
    // Never claim false dependencies here: read-modify-write ordering matters.
    #pragma HLS array_partition variable=partial_sums complete dim=1
    #pragma HLS array_partition variable=partial_sums cyclic factor=P_DIMENSION dim=3
    #pragma HLS array_partition variable=partial_counts complete dim=1
    #pragma HLS array_partition variable=partial_distortion complete dim=1
    if (n>=N || k>=K) return; // API uses final indices, not counts.
    // Initial centers are small: read them once, keep/reuse them locally.
    for (unsigned int c=0; c<=k; ++c) {
        #pragma HLS loop_tripcount min=1 max=K
        data_type packed;
        packed=cntr_pos_init[c];
        for (int d=0; d<D; ++d) {
            for (int lane=0; lane<P_POINT; ++lane) {
                #pragma HLS unroll
                centers[lane][c][d]=get_coord_type_vector_item(packed.value,d);
            }
        }
    }
    #pragma HLS bind_storage variable=resident_points type=ram_1p impl=bram
    unsigned resident_count = n+1 < RESIDENT ? n+1 : RESIDENT;
    preload_prefix: for (unsigned i=0; i<resident_count; ++i) {
        #pragma HLS pipeline II=1
        #pragma HLS loop_tripcount min=1 max=RESIDENT
        resident_points[i]=data[i];
    }
    data_type output[K];
    coord_type_ext distortion[K];
    // Lloyd loop: unlike a CNN layer, each iteration needs centers produced
    // by the preceding iteration. Reload points from DRAM on EVERY pass.
    // LOOP_TRIPCOUNT pragmas below help report estimates; they do not execute
    // extra iterations or change the actual runtime bounds.
    for (int iter=0; iter<L; ++iter) {
        reset_partials();
        // Preserve partial sums across batches. Centers stay fixed for the pass.
        process_iteration(data,n+1,k);
        // Update once after ALL batches, not after each batch.
        update_centres(k,output,distortion);
    }
    // Final results go back to device DRAM, then the host reads and checks them.
    for (unsigned int c=0; c<=k; ++c) {
        #pragma HLS loop_tripcount min=1 max=K
        clusters_out[c].value=output[c].value;
        distortion_out[c]=distortion[c];
    }
}
