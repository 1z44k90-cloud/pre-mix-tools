#pragma once
#include "../../../core/nacf.hpp"
#include <array>
#include <cmath>
#include <cstddef>

namespace product_lab {
struct Controls {
  unsigned mask = 0xfff;
  double amount = 1., speed_ms = 25., tolerance = 8., hysteresis = 6.;
  bool bypass = false;
};

// P1/B causal two-head delay. At the slowest accepted F0 its span is
// 4*48000/60 = 3200 samples. Extra slots cover the base delay and interpolation.
class Reader {
 public:
  void reset() noexcept { write_ = 0; count_ = 0; phase_ = 0.; }
  double tick(double x, double span, double ratio, bool dry, double base = 2.) noexcept {
    double y = x;
    if (!dry) {
      y = 0.;
      for (double offset : {0., .5}) {
        double p = phase_ + offset;
        if (p >= 1.) p -= 1.;
        const double delay = base + span * p;
        if (delay > count_) continue;  // P1 np.interp(left=0)
        const int whole = static_cast<int>(delay);
        const double fraction = delay - whole;
        const double a = history_[(write_ - whole) & mask_];
        const double b = history_[(write_ - whole - 1) & mask_];
        const double gain = std::sin(3.14159265358979323846*p);
        y += gain*gain * (a + fraction*(b-a));
      }
    }
    history_[write_] = x;
    write_ = (write_ + 1) & mask_;
    if (count_ < size_) ++count_;
    phase_ += (1. - ratio)/span;
    phase_ -= std::floor(phase_);
    return y;
  }
 private:
  static constexpr int size_ = 4096, mask_ = size_ - 1;
  std::array<double, size_> history_{};
  int write_{}, count_{};
  double phase_{};
};

// P3 retains its original policy. R1 uses the same detector, controller and reader.
template<bool centered>
class BasicStream {
 public:
  static constexpr int latency = centered ? 1602 : 0;
  bool prepare(int rate) noexcept {
    rate_ = detector_.prepare(rate,32) ? rate : 0;
    reset();
    return rate_ != 0;
  }
  void reset() noexcept {
    detector_.reset();
    reader_.reset();
    if constexpr (centered) {
      dry_.fill(0.);
      dry_pos_ = 0;
      gate_ = 0.;
      active_span_ = .020 * rate_;
    }
    previous_ = 0;
    note_ = -1;
    cents_ = 0.;
    ratio_ = 1.;
    span_ = .020 * rate_;
  }
  bool controls(const Controls& settings) noexcept {
    if (!(settings.mask & 0xfff) || settings.mask > 0xfff ||
        !(settings.amount >= 0. && settings.amount <= 1.) ||
        !nonnegative(settings.speed_ms) || !nonnegative(settings.tolerance) ||
        !nonnegative(settings.hysteresis)) return false;
    controls_ = settings;
    return true;
  }
  template<class Sample>
  void process(const Sample* input, Sample* output, std::size_t length) noexcept {
    for (std::size_t i = 0; i < length; ++i) {
      const double x = input[i];
      if (rate_ == 0) {
        if constexpr (centered) {
          output[i] = dry_[dry_pos_];
          dry_[dry_pos_] = x;
          if (++dry_pos_ == latency) dry_pos_ = 0;
        } else output[i] = x;
        continue;
      }
      if constexpr (centered) {
        const double dry = dry_[dry_pos_];
        dry_[dry_pos_] = x;
        if (++dry_pos_ == latency) dry_pos_ = 0;
        const bool enable = !controls_.bypass && controls_.amount > 0. && cents_ != 0.;
        // Linear complementary weights preserve identical paths at unity gain.
        const double step = 1. / (rate_ * .005);
        gate_ = enable ? std::min(1.,gate_+step) : std::max(0.,gate_-step);
        active_span_ += std::clamp(span_ - active_span_, -.25, .25);
        const double wet = reader_.tick(x,active_span_,ratio_,gate_ == 0.,
                                        latency - .5 * active_span_);
        output[i] = gate_ == 0. ? dry : dry + gate_*(wet-dry);
      } else output[i] = reader_.tick(x, span_, ratio_, controls_.bypass || cents_ == 0.);
      premix::NacfFrame frame;
      if (detector_.push(x,frame)) update(frame);
    }
  }
 private:
  static bool nonnegative(double x) noexcept { return std::isfinite(x) && x >= 0.; }
  void update(const premix::NacfFrame& frame) noexcept {
    if (frame.hz > 0.) {
      const double midi = 69 + 12*std::log2(frame.hz / 440.);
      const int octave = static_cast<int>(std::floor(midi / 12.));
      int nearest = 0;
      double distance = 1e6;
      for (int n = 12*(octave-1); n < 12*(octave+2); ++n) {
        if ((controls_.mask & (1u << ((n%12+12)%12))) && std::abs(n-midi) < distance) {
          nearest = n;
          distance = std::abs(n-midi);
        }
      }
      // Only retain a prior note still present in a changed mask.
      if (note_ >= 0 && (controls_.mask & (1u << (note_%12))) &&
          100*std::abs(note_-midi) <= 100*distance + controls_.hysteresis) nearest = note_;
      note_ = nearest;
      const double error = 100.*(nearest-midi);
      const double target = std::abs(error) > controls_.tolerance ? controls_.amount*error : 0.;
      const double alpha = controls_.speed_ms == 0. ? 1. :
          -std::expm1(-1000.*(frame.end-previous_) / (rate_*controls_.speed_ms));
      cents_ += alpha * (target-cents_);
      span_ = 4.*rate_/frame.hz;
    } else {
      note_ = -1;
      cents_ = 0.;
    }
    ratio_ = std::exp2(cents_/1200.);
    previous_ = frame.end;
  }
  int rate_{}, note_{-1};
  std::uint64_t previous_{};
  double cents_{}, span_{}, ratio_{1.};
  premix::Nacf detector_;
  Reader reader_;
  Controls controls_;
  std::array<double, centered ? latency : 0> dry_{};
  int dry_pos_{};
  double active_span_{}, gate_{};

};
using Stream = BasicStream<false>;
using R1Stream = BasicStream<true>;
} // namespace product_lab
