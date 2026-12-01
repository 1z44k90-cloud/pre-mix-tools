cmake_minimum_required(VERSION 3.25)
project(PitchPlugins VERSION 0.1.0 LANGUAGES C CXX)

if(NOT CMAKE_SYSTEM_NAME STREQUAL "Darwin")
    message(FATAL_ERROR "PITCH plugin bundles target macOS. Use the root project for portable tests.")
endif()
if(NOT CMAKE_OSX_ARCHITECTURES STREQUAL "x86_64" OR
   NOT CMAKE_OSX_DEPLOYMENT_TARGET VERSION_EQUAL "13.0")
    message(FATAL_ERROR "Set CMAKE_OSX_ARCHITECTURES=x86_64 and CMAKE_OSX_DEPLOYMENT_TARGET=13.0.")
endif()

set(IPLUG2_DIR "" CACHE PATH "Path to pinned iPlug2 checkout prepared by fetch-dependencies.sh")
if(NOT EXISTS "${IPLUG2_DIR}/iPlug2.cmake")
    message(FATAL_ERROR "Set IPLUG2_DIR to the checkout prepared by fetch-dependencies.sh.")
endif()
set(IPLUG_DEPLOY_PLUGINS OFF)
set(IPLUG2_UNIVERSAL OFF)
include("${IPLUG2_DIR}/iPlug2.cmake")
find_package(iPlug2 REQUIRED COMPONENTS IPlug)

include(CTest)
add_subdirectory(../.. "${CMAKE_BINARY_DIR}/portable")

iplug_add_plugin(PITCH
    FORMATS VST3 AU
    UI NONE
    SOURCES PitchPlugin.cpp
    DEFINES NO_IGRAPHICS SAMPLE_TYPE_FLOAT
    LINK pitch_core
)

if(NOT TARGET PITCH-vst3 OR NOT TARGET PITCH-au)
    message(FATAL_ERROR "Both the VST3 SDK and macOS AUv2 format are required.")
endif()
