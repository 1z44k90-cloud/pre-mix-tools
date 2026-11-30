#include "IPlug_include_in_plug_hdr.h"
#include "pass_through.hpp"

#include <cstddef>
#include <type_traits>

class PitchPlugin final : public iplug::Plugin {
public:
    explicit PitchPlugin(const iplug::InstanceInfo& info);

    void ProcessBlock(iplug::sample** inputs, iplug::sample** outputs,
                      int frame_count) override;
};

#include "IPlug_include_in_plug_src.h"

PitchPlugin::PitchPlugin(const iplug::InstanceInfo& info)
    : iplug::Plugin(info, iplug::MakeConfig(0, 1)) {
    MakeDefaultPreset();
}

void PitchPlugin::ProcessBlock(iplug::sample** inputs, iplug::sample** outputs,
                               int frame_count) {
    static_assert(std::is_same_v<iplug::sample, float>);

    // The negotiated layouts expose matching mono or stereo input/output.
    pitch::pass_through(inputs, outputs,
                        static_cast<std::size_t>(NOutChansConnected()),
                        static_cast<std::size_t>(frame_count));
}
