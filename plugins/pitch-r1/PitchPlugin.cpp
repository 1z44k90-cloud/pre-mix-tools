#include "IPlug_include_in_plug_hdr.h"
#include "../../benchmarks/product/p3/stream.hpp"

class PitchPlugin final : public iplug::Plugin {
public:
  explicit PitchPlugin(const iplug::InstanceInfo& info);
  void OnActivate(bool active) override {
    if (active) prepareEngine();
  }
  void OnReset() override {
    prepareEngine();
    SetLatency(product_lab::R1Stream::latency);
  }
  void ProcessBlock(iplug::sample** inputs, iplug::sample** outputs, int count) override;
private:
  void prepareEngine() {
    const double rate = GetSampleRate();
    engine_.prepare(rate == 44100. || rate == 48000. ? static_cast<int>(rate) : 0);
  }
  enum { Target, Amount, Speed, Bypass, Count };
  product_lab::R1Stream engine_;
};
#include "IPlug_include_in_plug_src.h"

PitchPlugin::PitchPlugin(const iplug::InstanceInfo& info)
  : iplug::Plugin(info, iplug::MakeConfig(Count, 1)) {
  static_assert(PLUG_LATENCY == product_lab::R1Stream::latency);
  GetParam(Target)->InitEnum("Target", 0, 13);
  const char* names[] = {"Chromatic","C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
  for (int i = 0; i < 13; ++i) GetParam(Target)->SetDisplayText(i, names[i]);
  GetParam(Amount)->InitDouble("Amount", 100., 0., 100., 1., "%");
  GetParam(Speed)->InitDouble("Speed", 25., 0., 200., 1., "ms");
  GetParam(Bypass)->InitBool("Internal bypass", false);
  MakeDefaultPreset();
  prepareEngine();  // A first render at the default rate may precede a host reset.
}
void PitchPlugin::ProcessBlock(iplug::sample** inputs, iplug::sample** outputs, int count) {
  if (count <= 0 || NOutChansConnected() < 1) return;
  if (NInChansConnected() < 1) {
    std::fill_n(outputs[0], count, 0.f);
    return;
  }
  const int target = GetParam(Target)->Int();
  product_lab::Controls controls;
  controls.mask = target ? 1u << (target-1) : 0xfff;
  controls.amount = .01 * GetParam(Amount)->Value();
  controls.speed_ms = GetParam(Speed)->Value();
  controls.bypass = GetParam(Bypass)->Bool();
  engine_.controls(controls);
  engine_.process(inputs[0], outputs[0], static_cast<std::size_t>(count));
}
