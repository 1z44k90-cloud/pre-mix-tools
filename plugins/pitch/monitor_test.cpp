#include "monitor.hpp"
#include <array>
#include <cstdio>

int main() {
    pitch::Monitor monitor;
    pitch::MonitorSnapshot snapshot;
    const auto read = [&] { return pitch::MonitorSnapshot::decode(snapshot.read()); };
    std::array<float, 256> block{};
    for (const int rate : {44100, 48000}) {
        for (const double cents : {-24., 0., 24.}) {
            monitor.reset(rate, snapshot);
            if (read().state != pitch::MonitorState::waiting || read().hz != 0.) return 1;
            const double hz = 440. * std::exp2(cents / 1200.);
            for (int n = 0; n < 32; ++n) {
                for (unsigned i = 0; i < block.size(); ++i) {
                    block[i] = std::sin(6.283185307179586 * (n * block.size() + i) * hz / rate);
                }
                monitor.process(block.data(), block.size(), snapshot);
            }
            const auto voiced = read();
            const auto note = pitch::nearest_note(voiced.hz);
            if (voiced.state != pitch::MonitorState::voiced || note.midi != 69 ||
                std::abs(note.cents - cents) > 1.0 || voiced.periodicity < 0.99) return 2;
            block.fill(0);
            for (int n = 0; n < 16; ++n) monitor.process(block.data(), block.size(), snapshot);
            if (read().state != pitch::MonitorState::unvoiced || read().hz || read().periodicity) return 3;
        }
    }
    monitor.reset(96000., snapshot);
    monitor.process(block.data(), block.size(), snapshot);
    if (read().state != pitch::MonitorState::unsupported || read().hz != 0.) return 4;
    std::puts("PASS: both rates, signed cents, A4, periodicity, silence, reset and unsupported rate");
}
