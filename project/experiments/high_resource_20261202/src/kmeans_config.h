#ifndef KMEANS_CONFIG_H
#define KMEANS_CONFIG_H

// ================================================================
// EDIT THE PARALLELISM VALUES TO CHOOSE THE HARDWARE CONFIGURATION.
// Save, then rebuild C simulation / C synthesis.
// ================================================================

// Points processed together. Allowed: 1, 2, 4, 8, 16.
#ifndef P_POINT
#define P_POINT 1
#endif

// Centroids compared together for each point. Allowed: 1, 2, 4, 8.
#ifndef P_CENTROID
#define P_CENTROID 1
#endif

// Coordinates calculated together per distance. Allowed: 1, 2, 4, 8, 16.
#ifndef P_DIMENSION
#define P_DIMENSION 1
#endif

// The four settings control different hardware:
//   DRAM --[BUFFER_POINTS point capacity]--> BRAM
//        --> P_POINT lanes
//             --> P_CENTROID engines per point
//                  --> P_DIMENSION coordinate units per engine
// Increasing parallelism does not increase N, K, or D.
//
// BRAM point-buffer capacity, not the size of the DRAM dataset.
// Keep fixed at 1024 while comparing the three parallelism settings.
#ifndef BUFFER_POINTS
#define BUFFER_POINTS 1024
#endif

// ================================================================
// FIXED WORKLOAD — keep these unchanged during the parameter study.
// If N/K/D change, regenerate the CSV dataset before testing.
// ================================================================
#define N 8192  // Number of input points
#define K 8     // Number of clusters
#define D 16    // Coordinates per point
#define L 1000     // K-means iterations

// Internal compatibility alias. No need to edit below this line.
#define P P_POINT
static_assert(BUFFER_POINTS >= 1 && BUFFER_POINTS <= N,
              "BUFFER_POINTS must be between 1 and N");
static_assert(P_POINT == 1 || P_POINT == 2 || P_POINT == 4 || P_POINT == 8 || P_POINT == 16,
              "P_POINT must be 1, 2, 4, 8 or 16");
static_assert(P_CENTROID == 1 || P_CENTROID == 2 || P_CENTROID == 4 || P_CENTROID == 8,
              "P_CENTROID must be 1, 2, 4 or 8");
static_assert(P_DIMENSION == 1 || P_DIMENSION == 2 || P_DIMENSION == 4 || P_DIMENSION == 8 || P_DIMENSION == 16,
              "P_DIMENSION must be 1, 2, 4, 8 or 16");
#endif
