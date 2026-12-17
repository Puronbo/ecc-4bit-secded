#ifndef ECC_HPP
#define ECC_HPP

#include "ecc.h"

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace ecc {

class error : public std::runtime_error {
public:
    explicit error(const std::string &message, std::size_t index = 0)
        : std::runtime_error(message), bad_index(index) {}

    std::size_t bad_index;
};

inline std::vector<std::uint8_t> encode(
    const std::vector<std::uint8_t> &input) {
    if (input.empty()) {
        return {};
    }
    std::vector<std::uint8_t> output(ecc_encoded_size(input.size()));
    if (ecc_encode_buffer(input.data(), input.size(), output.data()) != 0) {
        throw error("4-bit encode failed");
    }
    return output;
}

inline std::vector<std::uint8_t> decode(
    const std::vector<std::uint8_t> &input) {
    if (input.empty()) {
        return {};
    }
    if (input.size() % 2u != 0) {
        throw error("4-bit encoded length must be even");
    }
    std::vector<std::uint8_t> output(input.size() / 2u);
    std::size_t bad = 0;
    if (ecc_decode_buffer(input.data(), input.size(), output.data(), &bad) !=
        0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    return output;
}

inline std::vector<std::uint8_t> encode64(
    const std::vector<std::uint8_t> &input) {
    std::size_t size = ecc64_encoded_size(input.size());
    if (size == 0) {
        throw error("input is too large");
    }
    std::vector<std::uint8_t> output(size);
    if (ecc64_encode_buffer(input.empty() ? nullptr : input.data(),
                            input.size(), output.data()) != 0) {
        throw error("64-bit encode failed");
    }
    return output;
}

inline std::vector<std::uint8_t> decode64(
    const std::vector<std::uint8_t> &input) {
    if (input.empty() || input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit encoded length must be a nonzero multiple of 9");
    }
    std::size_t capacity = ecc64_decoded_capacity(input.size());
    std::vector<std::uint8_t> scratch(capacity > 0 ? capacity : 1u);
    std::size_t written = 0;
    std::size_t bad = 0;
    if (ecc64_decode_buffer(input.data(), input.size(), scratch.data(),
                            &written, &bad) != 0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    scratch.resize(written);
    return scratch;
}

inline std::vector<std::uint8_t> encode64_raw(
    const std::vector<std::uint8_t> &input) {
    if (input.empty()) {
        return {};
    }
    std::size_t size = ecc64_raw_encoded_size(input.size());
    if (size == 0) {
        throw error("input is too large");
    }
    std::vector<std::uint8_t> output(size);
    if (ecc64_encode_buffer_raw(input.data(), input.size(), output.data()) !=
        0) {
        throw error("64-bit raw encode failed");
    }
    return output;
}

inline std::vector<std::uint8_t> decode64_raw(
    const std::vector<std::uint8_t> &input) {
    if (input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit raw encoded length must be a multiple of 9");
    }
    if (input.empty()) {
        return {};
    }
    std::size_t capacity = ecc64_raw_decoded_capacity(input.size());
    if (capacity == 0) {
        throw error("invalid 64-bit raw encoded buffer");
    }
    std::vector<std::uint8_t> output(capacity);
    std::size_t written = 0;
    std::size_t bad = 0;
    if (ecc64_decode_buffer_raw(input.data(), input.size(), output.data(),
                                &written, &bad) != 0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    return output;
}

} // namespace ecc

#endif
