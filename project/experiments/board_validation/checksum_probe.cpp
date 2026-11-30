// E1 host: runs ddr_read_bench in each read mode, 1 warm-up + REPS timed
// runs per mode, checks the checksum against a CPU reference, and prints
// per-run kernel time and sustained read bandwidth.
//   Usage: bench_host a.xclbin [iterations=1000] [reps=10] [modes=012]
// Bandwidth = n_points * 32 B * iterations / kernel event time.
#define CL_TARGET_OPENCL_VERSION 120
#include <CL/cl.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
#include "bench_reference.h"

static void check(cl_int code, const char *op) {
    if (code != CL_SUCCESS) throw std::runtime_error(std::string(op) + ": OpenCL error " + std::to_string(code));
}

int main(int argc, char **argv) {
    try {
        if (argc < 2) { std::fprintf(stderr, "Usage: %s a.xclbin [iterations] [reps] [modes]\n", argv[0]); return 2; }
        unsigned iterations = argc > 2 ? (unsigned)std::atoi(argv[2]) : 1000;
        unsigned reps = argc > 3 ? (unsigned)std::atoi(argv[3]) : 10;
        std::string modes = argc > 4 ? argv[4] : "012";
        if (iterations == 0 || reps == 0) throw std::runtime_error("iterations and reps must be positive");

        const std::vector<uint32_t> words = make_words();
        uint64_t previous_expected = 0;
        const double bytes = double(N_POINTS) * WORD_BYTES * iterations;

        cl_uint pc = 0;
        check(clGetPlatformIDs(0, nullptr, &pc), "platform count");
        std::vector<cl_platform_id> platforms(pc);
        check(clGetPlatformIDs(pc, platforms.data(), nullptr), "platforms");
        cl_device_id device = nullptr;
        for (auto p : platforms) {
            char name[256] = {};
            check(clGetPlatformInfo(p, CL_PLATFORM_NAME, sizeof(name), name, nullptr), "platform name");
            if (std::string(name).find("Xilinx") == std::string::npos) continue;
            if (clGetDeviceIDs(p, CL_DEVICE_TYPE_ACCELERATOR, 1, &device, nullptr) == CL_SUCCESS) break;
            device = nullptr;
        }
        if (!device) throw std::runtime_error("No Xilinx accelerator found");
        cl_int err = 0;
        cl_context ctx = clCreateContext(nullptr, 1, &device, nullptr, nullptr, &err); check(err, "context");
        cl_command_queue q = clCreateCommandQueue(ctx, device, CL_QUEUE_PROFILING_ENABLE, &err); check(err, "queue");
        std::ifstream f(argv[1], std::ios::binary);
        if (!f) throw std::runtime_error("Cannot open xclbin");
        std::vector<unsigned char> bin((std::istreambuf_iterator<char>(f)), {});
        if (bin.empty()) throw std::runtime_error("Empty xclbin");
        const unsigned char *bp = bin.data(); size_t bs = bin.size(); cl_int bstat;
        cl_program prog = clCreateProgramWithBinary(ctx, 1, &device, &bs, &bp, &bstat, &err);
        check(err, "program"); check(bstat, "binary status");
        check(clBuildProgram(prog, 1, &device, nullptr, nullptr, nullptr), "build program");
        cl_kernel k = clCreateKernel(prog, "ddr_read_bench", &err); check(err, "kernel");

        size_t data_bytes = words.size() * sizeof(uint32_t);
        cl_mem data = clCreateBuffer(ctx, CL_MEM_READ_ONLY, data_bytes, nullptr, &err); check(err, "data buffer");
        cl_mem out = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, sizeof(uint64_t), nullptr, &err); check(err, "checksum buffer");
        cl_uint n = N_POINTS, iters = iterations, first_mode = 0;
        check(clSetKernelArg(k, 0, sizeof(data), &data), "arg 0");   // volatile view
        check(clSetKernelArg(k, 1, sizeof(data), &data), "arg 1");   // burst view, same buffer
        check(clSetKernelArg(k, 2, sizeof(n), &n), "arg 2");
        check(clSetKernelArg(k, 3, sizeof(iters), &iters), "arg 3");
        check(clSetKernelArg(k, 4, sizeof(first_mode), &first_mode), "arg 4");
        check(clSetKernelArg(k, 5, sizeof(out), &out), "arg 5");
        // Bind every argument before the first transfer, in the same order as
        // the K-means host. Writing the buffer before binding it (v1 of this host)
        // coincided with a zero checksum on the first launch of each process.
        check(clEnqueueWriteBuffer(q, data, CL_TRUE, 0, data_bytes, words.data(), 0, nullptr, nullptr), "write data");

        const char *emu = std::getenv("XCL_EMULATION_MODE");
        std::printf("Execution mode: %s\n", emu ? emu : "hardware");
        std::printf("DDR read benchmark: N=%u points x %u B x %u iterations = %.0f bytes per run\n",
                    N_POINTS, WORD_BYTES, iterations, bytes);
        std::printf("mode,run,kernel_us,GBps\n");
        size_t failures = 0, warmup_failures = 0;
        for (char mc : modes) {
            if (mc < '0' || mc > '2') throw std::runtime_error("modes must be digits 0-2");
            cl_uint mode = (cl_uint)(mc - '0');
            check(clSetKernelArg(k, 4, sizeof(mode), &mode), "arg 4");
            std::vector<double> us;
            for (unsigned r = 0; r <= reps; ++r) {   // r == 0 is the warm-up
                // Each invocation has a different CPU reference. Report stale and untouched outputs.
                iters = iterations + r;
                check(clSetKernelArg(k, 3, sizeof(iters), &iters), "diagnostic iterations");
                const uint64_t expected = reference_checksum(words, iters);
                uint64_t zero = 0xabc1234500000000ULL + r, got = 0;
                check(clEnqueueWriteBuffer(q, out, CL_TRUE, 0, sizeof(zero), &zero, 0, nullptr, nullptr), "clear checksum");
                cl_event ev;
                check(clEnqueueTask(q, k, 0, nullptr, &ev), "launch");
                check(clEnqueueReadBuffer(q, out, CL_TRUE, 0, sizeof(got), &got, 0, nullptr, nullptr), "read checksum");
                check(clFinish(q), "finish");
                cl_ulong b = 0, e = 0;
                check(clGetEventProfilingInfo(ev, CL_PROFILING_COMMAND_START, sizeof(b), &b, nullptr), "profile start");
                check(clGetEventProfilingInfo(ev, CL_PROFILING_COMMAND_END, sizeof(e), &e, nullptr), "profile end");
                clReleaseEvent(ev);
                double t = (e - b) / 1000.0;
                std::printf("DIAG mode=%u trial=%u iterations=%u expected=%016llx previous=%016llx got=%016llx sentinel=%016llx\n",
                            mode,r,iters,(unsigned long long)expected,(unsigned long long)previous_expected,
                            (unsigned long long)got,(unsigned long long)zero);
                previous_expected = expected;
                if (got != expected) {
                    if (r == 0) ++warmup_failures; else ++failures;
                    std::printf("CHECKSUM MISMATCH mode %u run %u: got %016llx expected %016llx\n", mode, r,
                                (unsigned long long)got, (unsigned long long)expected);
                }
                if (r == 0) { std::printf("%u,warmup,%.3f,%.4f\n", mode, t, bytes / (t * 1e3)); continue; }
                us.push_back(t);
                std::printf("%u,%u,%.3f,%.4f\n", mode, r, t, bytes / (t * 1e3));
            }
            std::sort(us.begin(), us.end());
            double med = us.size() % 2 ? us[us.size() / 2] : (us[us.size() / 2 - 1] + us[us.size() / 2]) / 2;
            std::printf("SUMMARY mode %u: n=%zu median %.3f ms (%.4f GB/s), best %.3f ms, max %.3f ms\n", mode,
                        us.size(), med / 1000, bytes / (med * 1e3), us.front() / 1000, us.back() / 1000);
        }
        if (emu) std::printf("Emulation timings are NOT board performance measurements.\n");
        // Timed runs decide the result; a warm-up mismatch is reported, not hidden.
        std::printf("Warm-up checksum mismatches (untimed, excluded): %zu\n", warmup_failures);
        std::printf("%s: %zu checksum mismatches\n", failures ? "TEST FAILED" : "TEST PASSED", failures);
        clReleaseMemObject(data); clReleaseMemObject(out); clReleaseKernel(k);
        clReleaseProgram(prog); clReleaseCommandQueue(q); clReleaseContext(ctx);
        return failures ? 1 : 0;
    } catch (const std::exception &e) { std::fprintf(stderr, "ERROR: %s\n", e.what()); return 1; }
}
