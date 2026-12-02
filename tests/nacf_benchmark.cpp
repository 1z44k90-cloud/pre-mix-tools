// Offline CPU evidence on CI. --paced runs 600 wall-clock seconds per setting
// and also counts missed absolute completion deadlines on the measuring host.
#include "nacf.hpp"

#include <algorithm>
#include <chrono>
#include <charconv>
#include <ctime>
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

struct DiagnosticFrame {
    double releaseUs = 0.;
    double priorCompletionRelativeReleaseUs = 0.;
    double wakeLatenessUs = 0.;
    double entryLatenessUs = 0.;
    double processWallUs = 0.;
    double threadCpuUs = 0.;
    double instrumentedWallUs = 0.;
    double completionLatenessUs = 0.;
    bool sleepRequested = false;
    bool executionOverrun = false;
    bool originalProcessAbsoluteMiss = false;
    bool absoluteMiss = false;
};

bool threadCpu(double& microseconds) {
    timespec stamp{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &stamp) != 0) return false;
    microseconds = stamp.tv_sec * 1.0e6 + stamp.tv_nsec / 1.0e3;
    return true;
}

bool parseInteger(const char* text, int& value) {
    const std::string_view input(text);
    const auto result = std::from_chars(input.data(), input.data() + input.size(), value);
    return result.ec == std::errc{} && result.ptr == input.data() + input.size();
}

int diagnose(int rate, int block, int window, int seconds) {
    premix::Nacf detector;
    if (!detector.prepare(rate, window)) return 2;
    const auto audio = recording(rate);
    Summary warmup;
    process(detector, audio.data(), rate, warmup);
    detector.reset();
    double cpuCheck = 0.;
    if (!threadCpu(cpuCheck)) {
        std::cerr << "Thread CPU clock unavailable; diagnostic invalid.\n";
        return 2;
    }
    timespec cpuResolution{};
    if (clock_getres(CLOCK_THREAD_CPUTIME_ID, &cpuResolution) != 0) return 2;
    // Empty probes quantify instrumentation on this host; no subtraction from gates.
    std::vector<double> emptyWall(256), emptyCpu(256);
    for (std::size_t i = 0; i < emptyWall.size(); ++i) {
        const auto before = Clock::now();
        double cpuBefore = 0., cpuAfter = 0.;
        if (!threadCpu(cpuBefore)) return 2;
        const auto entered = Clock::now();
        const auto left = Clock::now();
        if (!threadCpu(cpuAfter) || cpuAfter < cpuBefore) return 2;
        const auto after = Clock::now();
        emptyWall[i] = Micros(after - before).count();
        emptyCpu[i] = cpuAfter - cpuBefore;
        if (left < entered) return 2;
    }
    std::sort(emptyWall.begin(), emptyWall.end());
    std::sort(emptyCpu.begin(), emptyCpu.end());
    const std::size_t blocks = (static_cast<std::size_t>(rate) * seconds + block - 1) / block;
    // All memory and fixture work precedes the measured stream. CSV is written
    // only after timing, so terminal or disk latency cannot cause a measured miss.
    std::vector<DiagnosticFrame> frames(blocks);
    std::vector<double> orderedWall(blocks);
    const double deadlineUs = 1.0e6 * block / rate;
    const auto at = [&](std::size_t index) {
        return std::chrono::duration_cast<Clock::duration>(
            Seconds(static_cast<double>(index) * block / rate));
    };
    std::size_t executionOverruns = 0, completionMisses = 0, originalProcessMisses = 0, offset = 0;
    Summary summary;
    const auto start = Clock::now();
    auto priorCompletion = start;
    for (std::size_t i = 0; i < blocks; ++i) {
        auto& frame = frames[i];
        const auto release = start + at(i);
        frame.releaseUs = Micros(release - start).count();
        frame.priorCompletionRelativeReleaseUs = Micros(priorCompletion - release).count();
        frame.sleepRequested = Clock::now() < release;
        std::this_thread::sleep_until(release);
        const auto awake = Clock::now();
        double cpuBefore = 0., cpuAfter = 0.;
        if (!threadCpu(cpuBefore)) return 2;
        const auto entered = Clock::now();
        process(detector, audio.data() + offset, block, summary);
        const auto left = Clock::now();
        if (!threadCpu(cpuAfter) || cpuAfter < cpuBefore) return 2;
        frame.wakeLatenessUs = Micros(awake - release).count();
        frame.entryLatenessUs = Micros(entered - release).count();
        frame.processWallUs = Micros(left - entered).count();
        frame.threadCpuUs = cpuAfter - cpuBefore;
        frame.executionOverrun = frame.processWallUs > deadlineUs;
        frame.originalProcessAbsoluteMiss = left > start + at(i + 1);
        originalProcessMisses += frame.originalProcessAbsoluteMiss;
        executionOverruns += frame.executionOverrun;
        orderedWall[i] = frame.processWallUs;
        offset = (offset + block) % rate;
        // Includes CPU probes and per-block record bookkeeping. Absolute misses
        // are never cleared by attributing time to scheduling or instrumentation.
        const auto complete = Clock::now();
        priorCompletion = complete;
        frame.instrumentedWallUs = Micros(complete - awake).count();
        frame.completionLatenessUs = Micros(complete - (start + at(i + 1))).count();
        frame.absoluteMiss = frame.completionLatenessUs > 0.;
        completionMisses += frame.absoluteMiss;
    }
    std::this_thread::sleep_until(start + at(blocks));
    const double wallSeconds = Seconds(Clock::now() - start).count();
    const auto width = static_cast<std::size_t>(std::lround(rate * window / 1000.));
    const auto expected = 1 + (blocks * block - width) / (rate / 100);
    if (summary.emitted != expected || !std::isfinite(summary.checksum) || summary.checksum <= 0.) {
        std::cerr << "Invalid diagnostic stream.\n";
        return 2;
    }
    std::sort(orderedWall.begin(), orderedWall.end());
    const double p99 = orderedWall[static_cast<std::size_t>(std::ceil(.99 * blocks)) - 1];
    const bool passed = p99 <= .25 * deadlineUs && executionOverruns == 0 && completionMisses == 0;
    utsname host{};
    if (uname(&host) != 0) return 2;
    std::cerr << std::fixed << std::setprecision(3)
              << "# NACF diagnostic; rate=" << rate << "; block=" << block
              << "; window_ms=" << window << "; seconds=" << seconds << "; wall_seconds=" << wallSeconds << '\n'
              << "# host=" << host.sysname << ' ' << host.release << ' ' << host.machine
              << "; compiler=" << __VERSION__ << '\n'
              << "# p99_wall_us=" << p99 << "; p99_budget_percent=" << p99 / deadlineUs * 100
              << "; execution_overruns=" << executionOverruns << "; absolute_misses=" << completionMisses
              << "; original_process_absolute_misses=" << originalProcessMisses << '\n'
              << "# thread_cpu_clock_resolution_us=" << cpuResolution.tv_sec * 1.0e6 + cpuResolution.tv_nsec / 1.0e3
              << "; empty_probe_wall_p50_us=" << emptyWall[127] << "; empty_probe_wall_p99_us=" << emptyWall[253]
              << "; empty_probe_cpu_p50_us=" << emptyCpu[127] << "; empty_probe_cpu_p99_us=" << emptyCpu[253] << '\n' 
              << "# gate_observed=" << (passed ? "PASS" : "FAIL")
              << "; qualification=" << (seconds == 600 ? "single_configuration_only" : "SHORT_DIAGNOSTIC_ONLY") << '\n'
              << "# Thread CPU interval encloses process and two steady-clock probes. Instrumentation adds overhead.\n"
              << "# Wall minus CPU is an approximate residual, can be negative, and does not identify a cause.\n"
              << "# Wake lateness includes overdue releases following earlier misses; sleep_requested distinguishes catch-up blocks.\n"
              << "# Absolute completion includes CPU probes and record bookkeeping; original wall-time gates remain active.\n"
              << "# Previous completion relative to release records backlog; positive values mean already late.\n";
    std::cout << std::fixed << std::setprecision(3)
              << "block_index,release_us,previous_completion_relative_release_us,sleep_requested,wake_lateness_us,entry_lateness_us,process_wall_us,thread_cpu_us,process_wall_minus_cpu_us,instrumented_wall_us,completion_lateness_us,execution_overrun,original_process_absolute_miss,absolute_miss\n";
    for (std::size_t i = 0; i < blocks; ++i) {
        const auto& frame = frames[i];
        std::cout << i << ',' << frame.releaseUs << ',' << frame.priorCompletionRelativeReleaseUs << ',' << frame.sleepRequested << ','
                  << frame.wakeLatenessUs << ',' << frame.entryLatenessUs << ','
                  << frame.processWallUs << ',' << frame.threadCpuUs << ','
                  << frame.processWallUs - frame.threadCpuUs << ',' << frame.instrumentedWallUs << ','
                  << frame.completionLatenessUs << ',' << frame.executionOverrun << ',' << frame.originalProcessAbsoluteMiss << ',' << frame.absoluteMiss << '\n';
    }
    if (!std::cout) return 2;
    return passed ? 0 : 1;
}
} // namespace

int main(int argc, char** argv) {
    if (argc > 1 && std::string_view(argv[1]) == "--diagnose") {
        int rate = 0, block = 0, window = 0, seconds = 600;
        if ((argc != 5 && argc != 6) || !parseInteger(argv[2], rate) ||
            !parseInteger(argv[3], block) || !parseInteger(argv[4], window) ||
            (argc == 6 && !parseInteger(argv[5], seconds)) ||
            (rate != 44100 && rate != 48000) || (block != 64 && block != 128 && block != 256) ||
            (window != 24 && window != 32) || seconds < 1 || seconds > 600) {
            std::cerr << "Usage: nacf_benchmark --diagnose RATE BLOCK WINDOW [SECONDS=600]\n"
                      << "RATE 44100/48000; BLOCK 64/128/256; WINDOW 24/32; SECONDS 1..600.\n";
            return 2;
        }
        return diagnose(rate, block, window, seconds);
    }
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
