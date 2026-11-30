#include "pass_through.hpp"

#include <array>
#include <cstdlib>
#include <cstring>
#include <iostream>

namespace {

using Channel = std::array<float, 4>;

bool compare(const Channel& actual, const Channel& expected, const char* scenario) {
    if (std::memcmp(actual.data(), expected.data(), actual.size() * sizeof(float)) == 0) {
        return true;
    }

    std::cerr << "Pass-through mismatch: " << scenario << '\n';
    return false;
}

} // namespace

int main() {
    const Channel left{-1.0f, -0.0f, 0.25f, 1.0f};
    const Channel right{0.0f, 0.75f, -0.5f, -1.0f};
    Channel left_output{};
    Channel right_output{};
    const float* inputs[]{left.data(), right.data()};
    float* outputs[]{left_output.data(), right_output.data()};

    pitch::pass_through(nullptr, nullptr, 0, left.size());
    pitch::pass_through(nullptr, nullptr, 2, 0);
    pitch::pass_through(inputs, outputs, 1, left.size() - 1);
    if (!compare(left_output, Channel{-1.0f, -0.0f, 0.25f, 0.0f}, "partial mono block") ||
        !compare(right_output, Channel{}, "untouched channel")) {
        return EXIT_FAILURE;
    }

    pitch::pass_through(inputs, outputs, 2, left.size());
    if (!compare(left_output, left, "left channel") ||
        !compare(right_output, right, "right channel")) {
        return EXIT_FAILURE;
    }

    const float* in_place_inputs[]{left_output.data(), right_output.data()};
    pitch::pass_through(in_place_inputs, outputs, 2, left.size());
    if (!compare(left_output, left, "in-place left") ||
        !compare(right_output, right, "in-place right")) {
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}
