#pragma once

#include <cstddef>

namespace pitch {

// Copies a planar floating-point block with zero added latency. Each output
// channel must equal its input channel or be disjoint from all input channels.
// Each channel must have at least frame_count samples. Empty blocks may use
// null channel arrays. The caller supplies all storage.
void pass_through(const float* const* inputs,
                  float* const* outputs,
                  std::size_t channel_count,
                  std::size_t frame_count) noexcept;

} // namespace pitch
