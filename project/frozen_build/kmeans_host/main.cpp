/*
 * ARM HOST / MAIN APPLICATION (the role of cnn_host/cnn.cpp in Lab 3)
 *
 * CSV -> CPU vectors -> OpenCL DRAM buffers -> FPGA kernel -> DRAM results
 *          |                                                  |
 *          +-> independent CPU reference ----------------> compare
 *
 * __VITIS_CL__ build: executes the OpenCL path (board or software emulation).
 * CPU-only build: calculates a reference, but never launches the FPGA kernel.
 * Do not confuse an x86 software-emulation run with a physical-board run.
 */
#include "reference.h"
#include <chrono>
#include <cstdio>
#include <iterator>
#ifdef __VITIS_CL__
#define CL_TARGET_OPENCL_VERSION 120
#include <CL/cl.h>
static void check(cl_int code, const char *operation) {
    if (code!=CL_SUCCESS) throw std::runtime_error(std::string(operation)+": OpenCL error "+std::to_string(code));
}
#endif

int main(int argc, char **argv) {
    try {
#ifdef __VITIS_CL__
        if (argc!=3) { std::fprintf(stderr,"Usage: %s kmeans.xclbin data_directory\n",argv[0]); return 2; }
        const std::string data_dir=argv[2];
#else
        if (argc!=2) { std::fprintf(stderr,"Usage: %s data_directory\n",argv[0]); return 2; }
        const std::string data_dir=argv[1];
#endif
        std::printf("Configuration: %s; kernel: lloyds_algorithm_top; linked fixed clock: %d MHz\n", BOARD_CONFIG_NAME, BOARD_LINK_CLOCK_MHZ);
        auto points=read_coordinates(data_dir+"/points.csv",N);
        auto initial=read_coordinates(data_dir+"/initial_centers.csv",K);
        // Reference runs before timing starts, so its CPU work is not charged
        // to accelerator time. Both paths use the same input/initial centers.
        auto expected=reference_kmeans(points,initial);
        std::printf("K-means: N=%d K=%d D=%d iterations=%d point_lanes=%d\n",N,K,D,L,P);
        std::printf("BRAM point buffer: %d points (%zu bytes)\n", BUFFER_POINTS, size_t(BUFFER_POINTS)*D*sizeof(int16_t));
        std::printf("Expected point reads: %zu bytes per iteration, %zu bytes over %d iterations (not measured bandwidth)\n",
                    points.size()*sizeof(int16_t), points.size()*sizeof(int16_t)*L, L);
        std::printf("Input points: %zu bytes; initial centers: %zu bytes\n",points.size()*2,initial.size()*2);
#ifndef __VITIS_CL__
        std::printf("CPU reference completed; FPGA kernel NOT executed.\n");
        std::printf("First center: ");
        for(int d=0;d<D;++d) std::printf("%d%s",expected.centers[d],d+1==D?"\n":",");
        return 0;
#else
        // 1. Select the Xilinx accelerator, just as in Lab 3.
        cl_uint platform_count=0;
        check(clGetPlatformIDs(0,nullptr,&platform_count),"platform count");
        std::vector<cl_platform_id> platforms(platform_count);
        check(clGetPlatformIDs(platform_count,platforms.data(),nullptr),"platforms");
        cl_device_id device=nullptr;
        for (auto platform:platforms) {
            char name[256]={};
            check(clGetPlatformInfo(platform,CL_PLATFORM_NAME,sizeof(name),name,nullptr),"platform name");
            if (std::string(name).find("Xilinx")==std::string::npos) continue;
            if (clGetDeviceIDs(platform,CL_DEVICE_TYPE_ACCELERATOR,1,&device,nullptr)==CL_SUCCESS) break;
            device=nullptr;
        }
        if(!device) throw std::runtime_error("No Xilinx accelerator found");
        cl_int err=0;
        cl_context context=clCreateContext(nullptr,1,&device,nullptr,nullptr,&err); check(err,"context");
        cl_command_queue queue=clCreateCommandQueue(context,device,CL_QUEUE_PROFILING_ENABLE,&err); check(err,"queue");
        std::ifstream binary_file(argv[1],std::ios::binary);
        if(!binary_file) throw std::runtime_error("Cannot open xclbin");
        std::vector<unsigned char> binary((std::istreambuf_iterator<char>(binary_file)),{});
        if(binary.empty()) throw std::runtime_error("Empty xclbin");
        const unsigned char *binary_ptr=binary.data(); size_t binary_size=binary.size(); cl_int binary_status;
        cl_program program=clCreateProgramWithBinary(context,1,&device,&binary_size,&binary_ptr,&binary_status,&err);
        check(err,"program"); check(binary_status,"binary status");
        check(clBuildProgram(program,1,&device,nullptr,nullptr,nullptr),"build program");
        cl_kernel kernel=clCreateKernel(program,"lloyds_algorithm_top",&err); check(err,"kernel");

        // 2. Device DRAM buffers. Kernel AXI reads these and fills local BRAM.
        Coordinates output(K*D);
        std::vector<int32_t> distortion(K);
        size_t point_bytes=points.size()*sizeof(int16_t), center_bytes=initial.size()*sizeof(int16_t);
        cl_mem input_buf=clCreateBuffer(context,CL_MEM_READ_ONLY,point_bytes,nullptr,&err); check(err,"input buffer");
        cl_mem initial_buf=clCreateBuffer(context,CL_MEM_READ_ONLY,center_bytes,nullptr,&err); check(err,"initial buffer");
        cl_mem distortion_buf=clCreateBuffer(context,CL_MEM_WRITE_ONLY,K*sizeof(int32_t),nullptr,&err); check(err,"distortion buffer");
        cl_mem output_buf=clCreateBuffer(context,CL_MEM_WRITE_ONLY,center_bytes,nullptr,&err); check(err,"output buffer");
        // Keep this order in sync with lloyds_algorithm.h and the generated
        // kernel.xml. Buffers are DRAM addresses; n/k are scalar control values.
        cl_uint n=N-1,k=K-1; // Kernel API takes final indices.
        check(clSetKernelArg(kernel,0,sizeof(input_buf),&input_buf),"arg 0");
        check(clSetKernelArg(kernel,1,sizeof(initial_buf),&initial_buf),"arg 1");
        check(clSetKernelArg(kernel,2,sizeof(n),&n),"arg 2");
        check(clSetKernelArg(kernel,3,sizeof(k),&k),"arg 3");
        check(clSetKernelArg(kernel,4,sizeof(distortion_buf),&distortion_buf),"arg 4");
        check(clSetKernelArg(kernel,5,sizeof(output_buf),&output_buf),"arg 5");

        // 3. Timed transfer -> kernel -> readback, excluding setup/reference work.
        // Outer wall time includes input writes and output reads, like Lab 3.
        // The event below measures only kernel execution, including its own
        // repeated AXI reads from DRAM. That is closer to the proposal metric.
        auto start=std::chrono::steady_clock::now();
        check(clEnqueueWriteBuffer(queue,input_buf,CL_TRUE,0,point_bytes,points.data(),0,nullptr,nullptr),"write points");
        check(clEnqueueWriteBuffer(queue,initial_buf,CL_TRUE,0,center_bytes,initial.data(),0,nullptr,nullptr),"write centers");
        cl_event event;
        // Queue is in-order: reads submitted after this task wait for it.
        check(clEnqueueTask(queue,kernel,0,nullptr,&event),"launch kernel");
        check(clEnqueueReadBuffer(queue,output_buf,CL_TRUE,0,center_bytes,output.data(),0,nullptr,nullptr),"read centers");
        check(clEnqueueReadBuffer(queue,distortion_buf,CL_TRUE,0,K*sizeof(int32_t),distortion.data(),0,nullptr,nullptr),"read distortion");
        check(clFinish(queue),"finish");
        double elapsed=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
        cl_ulong begin=0,end=0;
        check(clGetEventProfilingInfo(event,CL_PROFILING_COMMAND_START,sizeof(begin),&begin,nullptr),"profile start");
        check(clGetEventProfilingInfo(event,CL_PROFILING_COMMAND_END,sizeof(end),&end,nullptr),"profile end");
        // These numbers are useful as FPGA performance ONLY on real hardware.
        // Software emulation verifies function/ABI, not FPGA speed or bandwidth.
        const char *mode=std::getenv("XCL_EMULATION_MODE");
        std::printf("Execution mode: %s\n",mode?mode:"hardware");
        std::printf("Kernel event time: %.3f us; transfers + kernel + readback: %.3f us\n",(end-begin)/1000.0,elapsed);
        if(mode) std::printf("Emulation timings are NOT board performance measurements.\n");
        size_t errors=0;
        for(size_t i=0;i<output.size();++i) if(output[i]!=expected.centers[i]) ++errors;
        for(int c=0;c<K;++c) if(distortion[c]!=expected.distortion[c]) ++errors;
        std::printf("%s: %zu mismatches\n",errors?"TEST FAILED":"TEST PASSED",errors);
        clReleaseEvent(event); clReleaseMemObject(input_buf); clReleaseMemObject(initial_buf);
        clReleaseMemObject(output_buf); clReleaseMemObject(distortion_buf); clReleaseKernel(kernel);
        clReleaseProgram(program); clReleaseCommandQueue(queue); clReleaseContext(context);
        return errors?1:0;
#endif
    } catch(const std::exception &e) { std::fprintf(stderr,"ERROR: %s\n",e.what()); return 1; }
}
