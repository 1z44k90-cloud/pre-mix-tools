#include "nacf.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>

namespace {
bool in_audio = false;
unsigned allocations = 0;
void* allocate(std::size_t size) {
  if (in_audio) ++allocations;
  if (void* p = std::malloc(size ? size : 1)) return p;
  throw std::bad_alloc();
}
}
void* operator new(std::size_t size) { return allocate(size); }
void* operator new[](std::size_t size) { return allocate(size); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

namespace {
struct Golden { int rate, ms; std::uint64_t end; double hz, confidence; };
constexpr Golden expected[] = {
#include "nacf_expected.inc"
};
struct Input {
  std::uint32_t phase = 0, random = 15;
  double next(int i, int rate) {
    const int segment = 10 * i / rate;
    random = 1664525u * random + 1013904223u;
    int freq = 83;
    if (segment == 2) freq = 223;
    if (segment == 3) freq = 97 + 210 * (i - 3 * rate / 10) / (rate / 10);
    if (segment == 4) freq = 410;
    phase = (phase + (static_cast<std::uint64_t>(freq) << 24) / rate) & 0xffffff;
    auto triangle = [this](unsigned h) {
      return std::abs(static_cast<int>(((phase * h) & 0xffffff) >> 12) - 2048) - 1024;
    };
    if (!segment) return 0;
    if (segment == 2) return (static_cast<int>(random >> 21) - 1024) / 4096.;
    return (triangle(2) + triangle(3) + (segment == 1 ? 0 : triangle(1))) / 4096.;
  }
};

unsigned comparisons = 0;
double worst_cents = 0, worst_confidence = 0;
bool replay(premix::Nacf& detector, int rate, int ms, int block) {
  Input input;
  std::size_t first = 0;
  while (expected[first].rate != rate || expected[first].ms != ms) ++first;
  std::size_t row = first;
  int sample = 0, blocks = 0;
  constexpr int variable[] = {1, 256, 17, 64, 128, 7};
  while (sample < rate / 2) {
    const int count = block ? block : variable[blocks++ % 6];
    const int end = std::min(sample + count, rate / 2);
    double buffer[256];
    const int start = sample;
    for (; sample < end; ++sample) buffer[sample - start] = input.next(sample, rate);
    bool valid = true;
    in_audio = true;
    detector.processBlock(buffer, end - start, [&](const premix::NacfFrame& frame) {
      if (row >= sizeof(expected)/sizeof(*expected) || expected[row].rate != rate ||
          expected[row].ms != ms || frame.end <= static_cast<unsigned>(start) ||
          frame.end > static_cast<unsigned>(end)) { valid = false; return; }
      const auto& oracle = expected[row++];
      if (frame.end != oracle.end || !std::isfinite(frame.hz) ||
          !std::isfinite(frame.confidence) || frame.hz < 0 ||
          (frame.hz == 0) != (oracle.hz == 0)) { valid = false; return; }
      const double cents = oracle.hz ? std::abs(1200 * std::log2(frame.hz / oracle.hz)) : 0;
      const double confidence = std::abs(frame.confidence - oracle.confidence);
      worst_cents = std::max(cents, worst_cents);
      worst_confidence = std::max(confidence, worst_confidence);
      if (cents > 1 || confidence > 1e-8) valid = false;
      ++comparisons;
    });
    in_audio = false;
    if (!valid) return false;
  }
  return row > first && (row == sizeof(expected)/sizeof(*expected) ||
         expected[row].rate != rate || expected[row].ms != ms);
}
}
int main() {
  premix::Nacf detector;
  for (int rate : {44100, 48000}) {
    for (int ms : {32, 24}) {
      if (!detector.prepare(rate, ms)) return 1;
      for (int block : {64, 128, 256, 0}) {
        if (!replay(detector, rate, ms, block)) {
          std::fprintf(stderr, "Parity failure at %d Hz, %d ms, block %d\n", rate, ms, block);
          return 1;
        }
        detector.reset();
      }
      // Change configuration with stale history and a partially filled frame.
      premix::NacfFrame frame{};
      for (int i = 0; i < 500; ++i) detector.push(.7, frame);
    }
  }
  std::printf("%u frames; max %.9g cents; confidence %.9g; new/new[] calls %u\n",
              comparisons, worst_cents, worst_confidence, allocations);
  return allocations != 0;
}
