#pragma once

#include "nacf.hpp"

#include <atomic>
#include <cmath>
#include <cstdint>

namespace pitch {

enum class MonitorState { waiting, unsupported, unvoiced, voiced };

struct Reading {
    MonitorState state;
    double hz;
    double periodicity;
};

struct MusicalPitch {
    int midi;
    double cents;
};

// Called only by the editor for voiced frames. MIDI 69 = A4 = 440 Hz.
inline MusicalPitch nearest_note(double hz) noexcept {
    const double note = 69.0 + 12.0 * std::log2(hz / 440.0);
    const int nearest = static_cast<int>(std::lround(note));
    return {nearest, (note - nearest) * 100.0};
}

// One atomic store per completed frame. A stopped host ceases advancing the
// sequence, allowing the UI to expire its display even without a transport event.
class MonitorSnapshot {
public:
    using Word = std::uint64_t;
    static_assert(std::atomic<Word>::is_always_lock_free);
    Word read() const noexcept { return word_.load(std::memory_order_relaxed); }
    static Reading decode(Word word) noexcept {
        return {static_cast<MonitorState>((word >> 36) & 3),
                static_cast<double>(word & 0xfffffu) / 1000.0,
                static_cast<double>((word >> 20) & 0xffffu) / 65535.0};
    }

    void publish(MonitorState state, double hz = 0., double periodicity = 0.) noexcept {
        const Word frequency = static_cast<Word>(hz * 1000.0 + 0.5);
        const Word strength = static_cast<Word>(std::clamp(periodicity, 0.0, 1.0) * 65535.0 + 0.5);
        word_.store((++sequence_ << 38) | (static_cast<Word>(state) << 36)
                    | (strength << 20) | frequency, std::memory_order_relaxed);
    }
private:
    Word sequence_{}; // Single audio/lifecycle writer.
    std::atomic<Word> word_{0};
};

class Monitor {
public:
    void reset(double rate, MonitorSnapshot& display) noexcept {
        const int supported = rate == 44100.0 ? 44100 : rate == 48000.0 ? 48000 : 0;
        enabled_ = detector_.prepare(supported, 32);
        display.publish(enabled_ ? MonitorState::waiting : MonitorState::unsupported);
    }
    void process(const float* channel, std::size_t count, MonitorSnapshot& display) noexcept {
        if (!enabled_) return;
        detector_.processBlock(channel, count, [&](const premix::NacfFrame& frame) {
            display.publish(frame.hz > 0 ? MonitorState::voiced : MonitorState::unvoiced,
                            frame.hz, frame.confidence);
        });
    }
private:
    premix::Nacf detector_;
    bool enabled_{};
};

} // namespace pitch
