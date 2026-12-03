// Offline adapter for the unchanged production detector. Read native float64 PCM.
#include "nacf.hpp"
#include <cstdio>
#include <cstdlib>
int main(int argc, char** argv) {
  premix::Nacf detector;
  if (argc != 2 || !detector.prepare(std::atoi(argv[1]), 32)) return 1;
  double sample;
  premix::NacfFrame frame;
  while (std::fread(&sample, sizeof sample, 1, stdin) == 1) {
    if (detector.push(sample, frame))
      std::printf("%llu %.15g\n", static_cast<unsigned long long>(frame.end), frame.hz);
  }
  return std::ferror(stdin) ? 2 : 0;
}
