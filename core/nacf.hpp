// Causal C++17 port of benchmarks/f0/f0_compare.py::autocorrelation.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace premix {

struct NacfFrame {
  std::uint64_t end{};  // Exclusive sample position since reset; last input is end - 1.
  double hz{};
  double confidence{};  // Normalized peak periodicity (not calibrated probability).
};

class Nacf {
 public:
  bool prepare(int rate, int window_ms) noexcept {
    if ((rate != 44100 && rate != 48000) || (window_ms != 24 && window_ms != 32)) {
      window_ = 0;
      reset();
      return false;
    }
    rate_ = rate;
    window_ = (rate * window_ms + 500) / 1000;
    hop_ = rate / 100;
    first_lag_ = rate / 800;
    last_lag_ = (rate + 59) / 60;
    fft_size_ = 1;
    while (fft_size_ < 2 * window_ - 1) fft_size_ *= 2;
    for (int i = 1; i < fft_size_; ++i)
      reverse_[i] = (reverse_[i / 2] >> 1) | ((i & 1) * (fft_size_ / 2));
    for (int i = 0; i < fft_size_ / 2; ++i) {
      const double angle = -6.2831853071795864769 * i / fft_size_;
      roots_[i] = {std::cos(angle), std::sin(angle)};
    }
    reset();
    return true;
  }

  void reset() noexcept {
    end_ = 0;
    write_ = 0;
    remaining_ = window_;  // Every ring slot is overwritten before the first analysis.
  }

  bool push(double sample, NacfFrame& result) noexcept {
    if (window_ == 0) return false;
    ring_[write_] = sample;
    if (++write_ == window_) write_ = 0;
    ++end_;
    if (--remaining_ != 0) return false;
    remaining_ = hop_;
    result = {end_, 0., 0.};
    analyze(result);
    return true;
  }

  // Sink runs inline on each completed frame and must be audio-thread safe.
  template <typename Sample, typename Sink>
  void processBlock(const Sample* samples, std::size_t count, Sink&& emit) noexcept {
    NacfFrame frame;
    for (std::size_t i = 0; i < count; ++i)
      if (push(static_cast<double>(samples[i]), frame)) emit(frame);
  }

 private:
  struct Complex { double re, im; };

  // Input is written directly in bit-reversed order for the forward transform.
  void transform() noexcept {
    for (int width = 2; width <= fft_size_; width *= 2) {
      const int half = width / 2;
      const int stride = fft_size_ / width;
      for (int block = 0; block < fft_size_; block += width) {
        for (int j = 0; j < half; ++j) {
          const Complex a = work_[block + j];
          const Complex b = work_[block + j + half];
          const Complex w = roots_[j * stride];
          const double re = w.re * b.re - w.im * b.im;
          const double im = w.re * b.im + w.im * b.re;
          work_[block + j] = {a.re + re, a.im + im};
          work_[block + j + half] = {a.re - re, a.im - im};
        }
      }
    }
  }

  void analyze(NacfFrame& result) noexcept {
    double mean = 0.;
    for (int i = 0; i < window_; ++i) mean += ring_[i];
    if (!std::isfinite(mean)) return;
    mean /= window_;
    int source = write_;
    for (int i = 0; i < window_; ++i) {
      const double x = ring_[source] - mean;
      energy_[i + 1] = energy_[i] + x * x;
      work_[reverse_[i]] = {x, 0.};
      if (++source == window_) source = 0;
    }
    const double total = energy_[window_];
    if (total < window_ * 1e-10) return;
    for (int i = window_; i < fft_size_; ++i) work_[reverse_[i]] = {0., 0.};
    transform();

    // For real input, squared magnitude has even symmetry. Its forward transform
    // divided by N gives the same real autocorrelation as the inverse transform.
    for (int i = 0; i < fft_size_; ++i) {
      const int j = reverse_[i];
      if (j < i) continue;
      const Complex a = work_[i], b = work_[j];
      work_[j] = {a.re*a.re + a.im*a.im, 0.};
      work_[i] = {b.re*b.re + b.im*b.im, 0.};
    }
    transform();
    for (int lag = first_lag_ - 1; lag <= last_lag_ + 1; ++lag) {
      const double denominator = std::sqrt(energy_[window_ - lag]
                                      * std::max(0., total - energy_[lag]));
      scores_[lag] = denominator > 0. ? work_[lag].re / (fft_size_ * denominator) : 0.;
    }
    const auto peak = [this](int lag) {
      return scores_[lag] > scores_[lag - 1] && scores_[lag] >= scores_[lag + 1]
          && scores_[lag] >= 0.75;
    };
    double best = 0.;
    for (int lag = first_lag_; lag <= last_lag_; ++lag)
      if (peak(lag)) best = std::max(best, scores_[lag]);
    const double cutoff = std::max(0.75, 0.90 * best);
    for (int lag = first_lag_; lag <= last_lag_; ++lag) {
      if (!peak(lag) || scores_[lag] < cutoff) continue;
      const double left = scores_[lag - 1], center = scores_[lag], right = scores_[lag + 1];
      const double curvature = left - 2. * center + right;
      const double offset = curvature < 0. ? 0.5 * (left - right) / curvature : 0.;
      const double hz = rate_ / (lag + offset);
      if (hz >= 60. && hz <= 800.) {
        result.hz = hz;
        result.confidence = center;
      }
      return;
    }
  }

  static constexpr int kMaxWindow = 1536, kMaxFft = 4096, kMaxLag = 800;
  int rate_{}, window_{}, hop_{}, fft_size_{}, first_lag_{}, last_lag_{};
  int write_{}, remaining_{};
  std::uint64_t end_{};
  std::array<double, kMaxWindow> ring_{};
  std::array<double, kMaxWindow + 1> energy_{};
  std::array<double, kMaxLag + 2> scores_{};
  std::array<int, kMaxFft> reverse_{};
  std::array<Complex, kMaxFft / 2> roots_{};
  std::array<Complex, kMaxFft> work_{};
};

}  // namespace premix
