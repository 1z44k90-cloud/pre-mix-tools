#include "pass_through.hpp"

#include <cstring>

namespace pitch {

void pass_through(const float* const* inputs,
                  float* const* outputs,
                  std::size_t channel_count,
                  std::size_t frame_count) noexcept {
    if (frame_count == 0) {
        return;
    }

    for (std::size_t channel = 0; channel < channel_count; ++channel) {
        if (inputs[channel] != outputs[channel]) {
            std::memcpy(outputs[channel], inputs[channel], frame_count * sizeof(float));
        }
    }
}

} // namespace pitch
