#include "../p3/stream.hpp"
#include <cstdio>

int main() {
  for (int rate : {44100,48000}) {
    for (double cents : {-50.,50.,100.}) {
      for (int origin : {4000,5441,7603}) {
        product_lab::Reader reader;
        int first = -1, last = -1, peak = -1;
        double amplitude = 0.;
        for (int i = 0; i <= origin + 3202; ++i) {
          const double y = reader.tick(i == origin ? 1. : 0.,4.*rate/220.,
                                       std::exp2(cents/1200.),false, product_lab::R1Stream::latency - 2.*rate/220.);
          if (std::abs(y) > 1e-9) {
            if (first < 0) first = i-origin;
            last = i-origin;
            if (std::abs(y) > amplitude) { amplitude = std::abs(y); peak = i-origin; }
          }
        }
        if (first < 0 || last > 3202) return 1;
        std::printf("%d %.0f %d %d %d %d\n",rate,cents,origin,first,peak,last);
      }
    }
  }
}
