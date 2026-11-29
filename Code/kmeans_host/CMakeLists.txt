cmake_minimum_required(VERSION 3.20)
project(kmeans_host NONE)
set(VITIS_TARGET x86sim CACHE STRING "x86sim or hw")
set_property(CACHE VITIS_TARGET PROPERTY STRINGS x86sim hw)
get_filename_component(PROJECT_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
if(VITIS_TARGET STREQUAL "hw")
    set(HOST_MODE hw)
    set(HOST_BINARY kmeans_host)
else()
    set(HOST_MODE sw_emu)
    set(HOST_BINARY kmeans_host_x86)
endif()
add_custom_command(OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/kmeans_host"
    COMMAND bash "${PROJECT_ROOT}/scripts/build_host.sh" ${HOST_MODE}
    COMMAND ${CMAKE_COMMAND} -E copy "${PROJECT_ROOT}/build/host/${HOST_BINARY}" "${CMAKE_CURRENT_BINARY_DIR}/kmeans_host"
    DEPENDS main.cpp reference.h ../src/instance643.h ../src/kmeans_config.h ../scripts/build_host.sh
    VERBATIM)
add_custom_target(host_application ALL DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/kmeans_host")
