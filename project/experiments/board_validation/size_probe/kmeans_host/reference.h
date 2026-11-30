#ifndef KMEANS_REFERENCE_H
#define KMEANS_REFERENCE_H
#include "../src/instance643.h"
#include <cstdint>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <limits>

// Host buffers contain consecutive signed 16-bit coordinates, point-major.
// Each 16-coordinate point occupies 32 bytes, matching the HLS packed word.
using Coordinates = std::vector<int16_t>;
inline Coordinates read_coordinates(const std::string &path, int rows) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("Cannot open " + path);
    Coordinates data;
    std::string line;
    for (int r=0; r<rows; ++r) {
        if (!std::getline(input,line)) throw std::runtime_error("Too few rows in " + path);
        std::stringstream row(line);
        for (int d=0; d<D; ++d) {
            std::string token;
            if (!std::getline(row,token,',')) throw std::runtime_error("Missing coordinate in " + path);
            size_t end=0;
            long v=std::stol(token,&end);
            if (end!=token.size() || v < -32768 || v > 32767)
                throw std::runtime_error("Invalid int16 coordinate in " + path);
            data.push_back(static_cast<int16_t>(v));
        }
        if (std::getline(row,line,',')) throw std::runtime_error("Extra coordinate in " + path);
    }
    if (std::getline(input,line)) throw std::runtime_error("Extra row in " + path);
    return data;
}
struct ReferenceResult { Coordinates centers; std::vector<int32_t> distortion; };
inline ReferenceResult reference_kmeans(const Coordinates &points, Coordinates centers) {
    ReferenceResult result{centers, std::vector<int32_t>(K)};
    for (int iter=0; iter<L; ++iter) {
        std::vector<int64_t> sums(K*D,0), distortion(K,0);
        std::vector<int> counts(K,0);
        for (size_t i=0; i<points.size()/D; ++i) {
            int winner=0;
            int64_t best=std::numeric_limits<int64_t>::max();
            for (int c=0; c<K; ++c) {
                int64_t distance=0;
                for (int d=0; d<D; ++d) {
                    int64_t delta=int(points[i*D+d])-int(result.centers[c*D+d]);
                    distance+=(delta*delta)>>6;
                }
                if (distance<best) { best=distance; winner=c; }
            }
            ++counts[winner]; distortion[winner]+=best;
            for (int d=0; d<D; ++d) sums[winner*D+d]+=points[i*D+d];
        }
        for (int c=0; c<K; ++c) {
            if (distortion[c]>INT32_MAX) throw std::runtime_error("Reference distortion overflow");
            result.distortion[c]=static_cast<int32_t>(distortion[c]);
            for (int d=0; d<D; ++d) {
                if (sums[c*D+d]<INT32_MIN || sums[c*D+d]>INT32_MAX)
                    throw std::runtime_error("Reference sum overflow");
                result.centers[c*D+d]=sums[c*D+d]/(counts[c]?counts[c]:1);
            }
        }
    }
    return result;
}
#endif
