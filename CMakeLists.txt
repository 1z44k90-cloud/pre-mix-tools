cmake_minimum_required(VERSION 3.20)
project(PreMixTools VERSION 0.1.0 LANGUAGES CXX)

add_library(pitch_core STATIC core/pass_through.cpp)
target_include_directories(pitch_core PUBLIC core)
target_compile_features(pitch_core PUBLIC cxx_std_17)
set_target_properties(pitch_core PROPERTIES CXX_EXTENSIONS OFF POSITION_INDEPENDENT_CODE ON)

include(CTest)
if(BUILD_TESTING)
    add_executable(pitch_core_tests tests/pass_through_test.cpp)
    target_link_libraries(pitch_core_tests PRIVATE pitch_core)
    set_target_properties(pitch_core_tests PROPERTIES CXX_EXTENSIONS OFF)
    add_test(NAME pitch_core.pass_through COMMAND pitch_core_tests)

    add_executable(nacf_parity tests/nacf_test.cpp)
    target_link_libraries(nacf_parity PRIVATE pitch_core)
    add_test(NAME pitch_core.nacf_parity COMMAND nacf_parity)

    if(UNIX)
        add_executable(nacf_benchmark tests/nacf_benchmark.cpp)
        target_link_libraries(nacf_benchmark PRIVATE pitch_core)
    endif()
endif()
