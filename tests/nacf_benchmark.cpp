// Offline CPU evidence on CI. --paced runs 600 wall-clock seconds per setting
// and also counts missed absolute completion deadlines on the measuring host.
#include "nacf.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <string_view>
#include <thread>
#include <vector>

#include <sys/resource.h>
#include <sys/utsname.h>

namespace {
using Clock = std::chrono::steady_clock;
using Seconds = std::chrono::duration<double>;
using Micros = std::chrono::duration<double, std::micro>;

long peakRssKiB() {
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) != 0) return -1;
#if defined(__APPLE__)
    return usage.ru_maxrss / 1024;
#else
    return usage.ru_maxrss;
#endif
}

std::vector<double> recording(int rate) {
    // The final 256 samples wrap, so callback timing excludes fixture generation.
    std::vector<double> audio(rate + 256);
    constexpr double tau = 6.283185307179586;
    for (int i = 0; i < rate; ++i) {
        const double t = static_cast<double>(i) / rate;
        const double phase = tau * 187.0 * t + 0.38 * std::sin(tau * 5 * t);
        audio[i] = 0.52 * std::sin(phase) + 0.3 * std::sin(2 * phase + .2)
                   + 0.07 * std::sin(3 * phase + .1);
    }
    std::copy_n(audio.begin(), 256, audio.begin() + rate);
    return audio;
}

struct Summary {
    std::size_t emitted = 0;
    double checksum = 0.;
};

void process(premix::Nacf& detector, const double* input, int count,
             Summary& summary) {
    detector.processBlock(input, count, [&](const premix::NacfFrame& frame) {
        ++summary.emitted;
        summary.checksum += frame.hz;
    });
}

bool measure(int rate, int block, int window, bool paced, int seconds) {
    premix::Nacf detector;
    if (!detector.prepare(rate, window)) return false;
    const auto audio = recording(rate);
    Summary warmup;
    process(detector, audio.data(), rate, warmup);
    detector.reset();

    const std::size_t blocks = (static_cast<std::size_t>(rate) * seconds + block - 1) / block;
    std::vector<double> elapsedUs(blocks);
    const double deadlineUs = 1.0e6 * block / rate;
    const auto deadlineAt = [&](std::size_t index) {
        return std::chrono::duration_cast<Clock::duration>(
            Seconds(static_cast<double>(index) * block / rate));
    };
    std::size_t executionOverruns = 0;
    std::size_t completionMisses = 0;
    std::size_t offset = 0;
    Summary summary;
    const auto start = Clock::now();
    for (std::size_t i = 0; i < blocks; ++i) {
        if (paced) std::this_thread::sleep_until(start + deadlineAt(i));
        const auto entered = Clock::now();
        process(detector, audio.data() + offset, block, summary);
        const auto left = Clock::now();
        elapsedUs[i] = Micros(left - entered).count();
        executionOverruns += elapsedUs[i] > deadlineUs;
        if (paced) completionMisses += left > start + deadlineAt(i + 1);
        offset = (offset + block) % rate;
    }
    if (paced) std::this_thread::sleep_until(start + deadlineAt(blocks));
    const double wall = Seconds(Clock::now() - start).count();
    std::sort(elapsedUs.begin(), elapsedUs.end());
    const auto quantile = [&](double p) {
        return elapsedUs[static_cast<std::size_t>(std::ceil(p * blocks)) - 1];
    };
    const double p99 = quantile(.99);
    const auto windowSamples = static_cast<std::size_t>(std::lround(rate * window / 1000.0));
    const auto expected = 1 + (blocks * block - windowSamples) / (rate / 100);
    if (summary.emitted != expected || !std::isfinite(summary.checksum) || summary.checksum <= 0) {
        std::cerr << "Invalid measured stream at " << rate << "/" << block << "/" << window << '\n';
        return false;
    }
    std::cout << '|' << rate << '|' << block << '|' << window << '|' << blocks << '|'
              << wall << '|' << quantile(.50) << '|' << quantile(.95) << '|' << p99 << '|'
              << elapsedUs.back() << '|' << p99 * 100 / deadlineUs << '|'
              << executionOverruns << '|';
    if (paced) std::cout << completionMisses;
    else std::cout << "n/a";
    std::cout << '|' << peakRssKiB() << "|\n" << std::flush;
    return !paced || (p99 <= .25 * deadlineUs && executionOverruns == 0 && completionMisses == 0);
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 2 || (std::string_view(argv[1]) != "--offline" &&
                      std::string_view(argv[1]) != "--paced" && std::string_view(argv[1]) != "--smoke")) {
        std::cerr << "Usage: nacf_benchmark --offline | --paced | --smoke\n";
        return 2;
    }
    const bool paced = std::string_view(argv[1]) == "--paced";
    const int seconds = std::string_view(argv[1]) == "--smoke" ? 1 : 600;
    utsname host{};
    if (uname(&host) != 0) return 2;
    std::cout << "NACF " << argv[1] << " · " << host.sysname << ' ' << host.release
              << ' ' << host.machine << " · " << __VERSION__ << " · "
              << seconds << " s of synthetic audio per configuration.\n\n"
              << "Single detector, 10 ms hop, window-sized history, zero future samples. "
              << "Timing covers detector processing only. RSS is the process high-water mark. "
              << "Absolute deadline misses include wake-up jitter in paced mode.\n\n"
              << "|Hz|block|window ms|blocks|wall s|p50 µs|p95 µs|p99 µs|max µs|"
                 "p99 % budget|execution overruns|absolute misses|peak RSS KiB|\n"
              << "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
              << std::fixed << std::setprecision(3);
    bool passed = true;
    for (int window : {32, 24})
        for (int rate : {44100, 48000})
            for (int block : {64, 128, 256})
                if (!measure(rate, block, window, paced, seconds)) passed = false;
    return passed ? 0 : 1;
}
