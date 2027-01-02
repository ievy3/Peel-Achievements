# The engine as a shared library, for tools/bench/engine.py. Run by build_engine.py.
cmake_minimum_required(VERSION 3.16)
project(peel_ach_bench LANGUAGES C CXX)

# The C++ runtime goes into the library, so that it works with any Python.
set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreaded)
if (MSVC)
    add_compile_options(/utf-8)
endif()

add_subdirectory(../.. peel_achievements)

add_library(peel_ach SHARED $<TARGET_OBJECTS:peel_achievements> peel_ach.def)
set_target_properties(peel_ach PROPERTIES
    LINKER_LANGUAGE CXX
    # The generator expression keeps Visual Studio from adding a folder for the configuration.
    RUNTIME_OUTPUT_DIRECTORY $<1:${CMAKE_BINARY_DIR}/library>
    LIBRARY_OUTPUT_DIRECTORY $<1:${CMAKE_BINARY_DIR}/library>
)
if (WIN32)
    set_target_properties(peel_ach PROPERTIES PREFIX "")
endif()
target_link_libraries(peel_ach PRIVATE rcheevos)
