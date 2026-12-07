// Lab harness. stdin/stdout carry native-endian doubles. Diagnostics go to stderr.
#include "stream.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>

namespace {
bool measuring = false;
unsigned allocations = 0;
}
void* operator new(std::size_t n) {
  if (measuring) ++allocations;
  if (void* p = std::malloc(n ? n : 1)) return p;
  throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

int main(int argc, char** argv) {
  if (argc != 6) return 1;
  const int rate = std::atoi(argv[1]), block = std::atoi(argv[2]);
  const bool events = !std::strcmp(argv[5],"events"), reset = !std::strcmp(argv[5],"reset");
#ifdef PITCH_R1_TEST
  product_lab::R1Stream stream;
#else
  product_lab::Stream stream;
#endif
  product_lab::Controls controls;
  controls.amount = std::atof(argv[3]);
  controls.mask = std::strtoul(argv[4],nullptr,10);
  if (!stream.prepare(rate) || !stream.controls(controls) || block < 0 || block > 256) return 2;
  std::vector<double> input;
  double sample;
  while (std::fread(&sample,sizeof sample,1,stdin)) input.push_back(sample);
  if (std::ferror(stdin)) return 3;
  std::vector<double> output(input.size()), timings;
  timings.reserve(input.size()/17+8);
  const std::size_t points[] = {input.size()/4, input.size()/2, 3*input.size()/4};
  const int variable[] = {17,256,33,128,64};
  int event = 0, iteration = 0;
  for (std::size_t i = 0; i < input.size();) {
    if (events && event < 3 && i == points[event]) {
      if (event == 0) controls.bypass = true;
      if (event == 1) controls.bypass = false;
      if (event == 2) { controls.mask = 1u << 9; controls.amount = .5; controls.speed_ms = 0.; }
      if (!stream.controls(controls)) return 4;
      ++event;
    }
    if (reset && i == points[1]) stream.reset();
    auto count = std::min<std::size_t>(block ? block : variable[iteration++%5],input.size()-i);
    if (events && event < 3) count = std::min(count,points[event]-i);
    if (reset && i < points[1]) count = std::min(count,points[1]-i);
    measuring = true;
    auto start = std::chrono::steady_clock::now();
    stream.process(input.data()+i,output.data()+i,count);
    auto stop = std::chrono::steady_clock::now();
    measuring = false;
    timings.push_back(std::chrono::duration<double,std::micro>(stop-start).count());
    i += count;
  }
  if (!timings.empty()) {
    std::sort(timings.begin(),timings.end());
    std::fprintf(stderr,"%zu %u %.6f %.6f\n",sizeof(stream),allocations,
                 timings[static_cast<std::size_t>(std::ceil(timings.size()*.99))-1],timings.back());
  }
  return std::fwrite(output.data(),sizeof sample,output.size(),stdout) == output.size() && !allocations ? 0 : 5;
}
