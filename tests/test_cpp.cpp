#include "ecc.hpp"

#include <cstdio>
#include <cstring>
#include <stdexcept>

namespace {

int failures = 0;

void check(bool condition, const char *name) {
    if (!condition) {
        std::printf("FAIL %s\n", name);
        ++failures;
    }
}

} // namespace

int main() {
    check(ecc::encode(0x0a) == 0xd2, "known 4-bit codeword");
    check(ecc::encode(0x0f) == 0xff, "known 4-bit codeword");

    uint8_t data = 0;
    int corrected = -1;
    int position = -1;
    check(ecc::decode(0xd2, data, corrected, position) == 0, "clean 4-bit decode");
    check(data == 0x0a, "clean 4-bit data");
    check(corrected == 0, "clean 4-bit corrected");
    check(position == 0, "clean 4-bit position");

    for (int bit = 0; bit < 8; ++bit) {
        uint8_t corrupted = static_cast<uint8_t>(0xd2 ^ (1 << bit));
        data = 0;
        corrected = -1;
        position = -1;
        check(ecc::decode(corrupted, data, corrected, position) == 0,
              "single 4-bit decode");
        check(data == 0x0a, "single 4-bit data");
        check(corrected == 1, "single 4-bit corrected");
        check(position == bit + 1, "single 4-bit position");
    }

    for (int first = 0; first < 8; ++first) {
        for (int second = first + 1; second < 8; ++second) {
            uint8_t corrupted =
                static_cast<uint8_t>(0xd2 ^ (1 << first) ^ (1 << second));
            try {
                ecc::decode(corrupted, data, corrected, position);
                check(false, "double 4-bit rejected");
            } catch (const std::runtime_error &) {
                check(true, "double 4-bit rejected");
            }
        }
    }

    try {
        ecc::decode(0xd2 ^ 0x03, data, corrected, position);
        check(false, "double 4-bit rejected");
    } catch (const std::runtime_error &) {
        check(true, "double 4-bit rejected");
    }

    const std::vector<uint8_t> input{0x00, 0x0f, 0xa5, 0x5a, 0xff};
    const auto encoded = ecc::encode_buffer(input);
    check(encoded.size() == input.size() * 2, "4-bit encoded size");
    const auto decoded = ecc::decode_buffer(encoded);
    check(decoded == input, "4-bit buffer round trip");

    auto broken = encoded;
    broken[3] ^= 0x01;
    ecc::DecodeStats stats;
    const auto repaired = ecc::decode_buffer(broken, stats);
    check(repaired == input, "4-bit stats round trip");
    check(stats.bytes == input.size(), "4-bit stats bytes");
    check(stats.corrected_bits == 1, "4-bit stats corrected");
    check(stats.uncorrectable == 0, "4-bit stats clean");

    broken[3] ^= 0x01;
    broken[3] ^= 0x03;
    try {
        ecc::decode_buffer(broken);
        check(false, "4-bit double rejected");
    } catch (const std::runtime_error &) {
        check(true, "4-bit double rejected");
    }

    check(ecc::encoded_size(0) == 0, "4-bit zero size");
    check(ecc::encoded_size(3) == 6, "4-bit encoded size");
    check(ecc::encoded_size(std::numeric_limits<std::size_t>::max() / 2 + 1) ==
              0,
          "4-bit size overflow");

    // 64-bit mode
    check(ecc::encode64(0x0123456789abcdefULL) ==
              std::vector<uint8_t>{0xfc, 0xde, 0x79, 0x35, 0xe2, 0x59, 0xd1,
                                   0x48, 0x80},
          "known 64-bit codeword");

    uint64_t value = 0;
    corrected = -1;
    position = -1;
    const std::vector<uint8_t> code{0xfc, 0xde, 0x79, 0x35, 0xe2, 0x59, 0xd1,
                                    0x48, 0x80};
    check(ecc::decode64(code, value, corrected, position) == 0,
          "clean 64-bit decode");
    check(value == 0x0123456789abcdefULL, "clean 64-bit data");
    check(corrected == 0, "clean 64-bit corrected");
    check(position == 0, "clean 64-bit position");

    for (int bit = 0; bit < 72; ++bit) {
        auto corrupted = code;
        corrupted[bit / 8] ^= static_cast<uint8_t>(1u << (bit % 8));
        value = 0;
        corrected = -1;
        position = -1;
        check(ecc::decode64(corrupted, value, corrected, position) == 0,
              "single 64-bit decode");
        check(value == 0x0123456789abcdefULL, "single 64-bit data");
        check(corrected == 1, "single 64-bit corrected");
        check(position == bit + 1, "single 64-bit position");
    }

    const std::vector<uint8_t> payload64(37, 0x5a);
    const auto encoded64 = ecc::encode_buffer64(payload64);
    check(encoded64.size() == (payload64.size() + 7) / 8 * 9 + 9,
          "64-bit encoded size");
    std::size_t written = 0;
    ecc::DecodeStats stats64;
    const auto decoded64 =
        ecc::decode_buffer64(encoded64, written, stats64);
    check(written == payload64.size(), "64-bit written");
    check(decoded64 == payload64, "64-bit buffer round trip");
    check(stats64.bytes == payload64.size(), "64-bit stats bytes");
    check(stats64.corrected_bits == 0, "64-bit stats corrected");
    check(stats64.uncorrectable == 0, "64-bit stats clean");

    auto broken64 = encoded64;
    broken64[2 * 9 + 3] ^= 0x08;
    std::size_t written2 = 0;
    ecc::DecodeStats stats64b;
    const auto repaired64 =
        ecc::decode_buffer64(broken64, written2, stats64b);
    check(repaired64 == payload64, "64-bit stats round trip");
    check(stats64b.corrected_bits == 1, "64-bit stats corrected");

    broken64[2 * 9 + 3] ^= 0x08;
    broken64[2 * 9 + 3] ^= 0x18;
    try {
        ecc::decode_buffer64(broken64);
        check(false, "64-bit double rejected");
    } catch (const std::runtime_error &) {
        check(true, "64-bit double rejected");
    }
    broken64[2 * 9 + 3] ^= 0x18;

    check(ecc::encoded_size64(0) == 9, "64-bit empty size");
    check(ecc::encoded_size64(8) == 18, "64-bit one block size");
    check(ecc::decoded_capacity64(9) == 0, "64-bit capacity empty");
    check(ecc::decoded_capacity64(18) == 8, "64-bit capacity one block");
    check(ecc::encoded_size64(std::numeric_limits<std::size_t>::max()) == 0,
          "64-bit size overflow");

    // raw 64-bit mode
    const std::vector<uint8_t> raw_input{0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12,
                                         0x34, 0x56, 0x78};
    const auto raw_encoded = ecc::encode_buffer64_raw(raw_input);
    check(raw_encoded.size() == 2 * 9, "64-bit raw encoded size");
    std::size_t raw_written = 0;
    const auto raw_decoded = ecc::decode_buffer64_raw(raw_encoded, raw_written);
    check(raw_written == 16, "64-bit raw written");
    check(raw_decoded.size() == 16, "64-bit raw decoded size");
    check(std::memcmp(raw_decoded.data(), raw_input.data(),
                      raw_input.size()) == 0,
          "64-bit raw round trip");
    for (std::size_t i = raw_input.size(); i < 16; ++i) {
        check(raw_decoded[i] == 0, "64-bit raw zero padding");
    }

    auto raw_broken = raw_encoded;
    raw_broken[9 + 4] ^= 0x10;
    std::size_t raw_written2 = 0;
    ecc::DecodeStats raw_stats;
    const auto raw_repaired =
        ecc::decode_buffer64_raw(raw_broken, raw_written2, raw_stats);
    check(raw_repaired.size() == 16, "64-bit raw decoded size");
    check(raw_written2 == 16, "64-bit raw written");
    check(raw_stats.corrected_bits == 1, "64-bit raw corrected");
    check(std::memcmp(raw_repaired.data(), raw_input.data(),
                      raw_input.size()) == 0,
          "64-bit raw round trip");

    raw_broken[9 + 4] ^= 0x10;
    raw_broken[9 + 4] ^= 0x30;
    try {
        ecc::decode_buffer64_raw(raw_broken);
        check(false, "64-bit raw double rejected");
    } catch (const std::runtime_error &) {
        check(true, "64-bit raw double rejected");
    }
    raw_broken[9 + 4] ^= 0x30;

    check(ecc::encoded_size64_raw(0) == 0, "64-bit raw empty size");
    check(ecc::encoded_size64_raw(8) == 9, "64-bit raw one block size");
    check(ecc::encoded_size64_raw(9) == 18, "64-bit raw two block size");
    check(ecc::decoded_capacity64_raw(0) == 0, "64-bit raw capacity empty");
    check(ecc::decoded_capacity64_raw(9) == 8, "64-bit raw capacity one");
    check(ecc::decoded_capacity64_raw(18) == 16, "64-bit raw capacity two");
    check(ecc::encoded_size64_raw(std::numeric_limits<std::size_t>::max()) ==
              0,
          "64-bit raw size overflow");

    if (failures != 0) {
        std::printf("FAIL: %d checks\n", failures);
        return 1;
    }
    std::printf("PASS: C++ wrapper\n");
    return 0;
}
