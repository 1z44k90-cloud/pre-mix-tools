#include "IPlug_include_in_plug_hdr.h"
#include "editor.hpp"
#include "pass_through.hpp"

#include <cstddef>
#include <memory>
#include <type_traits>

class PitchPlugin final : public iplug::Plugin {
public:
    explicit PitchPlugin(const iplug::InstanceInfo& info);
    ~PitchPlugin() override { close_embedded_editor(embedded_); }

    void OnReset() override { monitor_.reset(GetSampleRate(), *display_); }
    void ProcessBlock(iplug::sample** inputs, iplug::sample** outputs,
                      int frame_count) override;
    void* OpenWindow(void* parent) override;
    void CloseWindow() override;
private:
    std::shared_ptr<pitch::MonitorSnapshot> display_{std::make_shared<pitch::MonitorSnapshot>()};
    pitch::Monitor monitor_;
    void* embedded_{};
};

#include "IPlug_include_in_plug_src.h"

PitchPlugin::PitchPlugin(const iplug::InstanceInfo& info)
    : iplug::Plugin(info, iplug::MakeConfig(0, 1)) {
    MakeDefaultPreset();
}

void PitchPlugin::ProcessBlock(iplug::sample** inputs, iplug::sample** outputs,
                               int frame_count) {
    static_assert(std::is_same_v<iplug::sample, float>);
    if (frame_count <= 0) return;
    const auto count = static_cast<std::size_t>(frame_count);
    if (NInChansConnected() > 0) monitor_.process(inputs[0], count, *display_);
    pitch::pass_through(inputs, outputs, static_cast<std::size_t>(NOutChansConnected()), count);
}

void* PitchPlugin::OpenWindow(void* parent) {
    close_embedded_editor(embedded_);
    void* view = open_monitor_editor(parent, display_);
    embedded_ = parent ? view : nullptr;
    OnUIOpen();
    return view;
}

void PitchPlugin::CloseWindow() {
    close_embedded_editor(embedded_);
    embedded_ = nullptr;
    OnUIClose();
}
