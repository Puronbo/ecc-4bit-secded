#include "ecc.hpp"

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {

int failures = 0;

void check(bool condition, const char *name) {
    if (!condition) {
        std::printf("FAIL %s\n", name);
        ++failures;
    }
}

template <typename Function>
void check_throws(Function function, const char *name) {
    try {
        function();
        check(false, name);
    } catch (const ecc::error &) {
        check(true, name);
    } catch (const std::exception &) {
        check(false, name);
    }
}

} // namespace

int main() {
    // 4-bit mode
    const std::vector<std::uint8_t> input{0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12};
    const std::vector<std::uint8_t> expected{0x00, 0x00, 0xff, 0x00, 0x2d,
                                             0xd2, 0xd2, 0x2d, 0xff, 0xff,
                                             0x99, 0x87};

    const auto encoded = ecc::encode(input);
    check(encoded == expected, "4-bit buffer vector");
    check(ecc::decode(encoded) == input, "4-bit buffer round trip");

    check(ecc::encode(std::vector<std::uint8_t>{}).empty(),
          "4-bit empty encode");
    check(ecc::decode(std::vector<std::uint8_t>{}).empty(),
          "4-bit empty decode");

    auto broken = encoded;
    broken[3] ^= 0x01;
    check(ecc::decode(broken) == input, "4-bit single-bit repair");

    broken[3] ^= 0x01;
    broken[3] ^= 0x03;
    check_throws([&] { (void)ecc::decode(broken); },
                 "4-bit double-bit rejected");
    check_throws([&] { (void)ecc::decode(std::vector<std::uint8_t>{0x00}); },
                 "4-bit odd length rejected");

    // 64-bit mode
    const std::vector<std::uint8_t> hello{0x68, 0x65, 0x6c, 0x6c, 0x6f};
    const std::vector<std::uint8_t> hello_encoded{
        0xc2, 0x56, 0x8c, 0x0d, 0xdb, 0x1b, 0x00, 0x00, 0x80, 0x2d,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
    check(ecc::encode64(hello) == hello_encoded, "64-bit hello vector");
    check(ecc::decode64(hello_encoded) == hello, "64-bit hello round trip");

    const std::vector<std::uint8_t> empty64{0x00, 0x00, 0x00, 0x00, 0x00,
                                            0x00, 0x00, 0x00, 0x00};
    check(ecc::encode64(std::vector<std::uint8_t>{}) == empty64,
          "64-bit empty encode");
    check(ecc::decode64(empty64).empty(), "64-bit empty decode");

    auto broken64 = hello_encoded;
    broken64[0] ^= 0x01;
    check(ecc::decode64(broken64) == hello, "64-bit single-bit repair");
    broken64[0] ^= 0x01;

    broken64[0] ^= 0x01;
    broken64[0] ^= 0x02;
    check_throws([&] { (void)ecc::decode64(broken64); },
                 "64-bit double-bit rejected");
    broken64[0] ^= 0x03;

    check_throws([&] { (void)ecc::decode64(std::vector<std::uint8_t>{0x00}); },
                 "64-bit short length rejected");
    broken64[9] ^= 0x03;
    check_throws([&] { (void)ecc::decode64(broken64); },
                 "64-bit length word double-bit rejected");
    broken64[9] ^= 0x03;

    // 64-bit raw mode (no length word)
    const std::vector<std::uint8_t> raw_input{0x00, 0x0f, 0xa5, 0x5a, 0xff,
                                              0x12, 0x34, 0x56, 0x78};
    const std::vector<std::uint8_t> raw_expected{
        0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12, 0x34, 0x56,
        0x78, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
    const auto raw_encoded = ecc::encode64_raw(raw_input);
    check(raw_encoded.size() == 18, "64-bit raw encoded size");
    check(ecc::decode64_raw(raw_encoded) == raw_expected,
          "64-bit raw round trip");

    const auto raw_empty = ecc::encode64_raw(std::vector<std::uint8_t>{});
    check(raw_empty.empty(), "64-bit raw empty encode");
    check(ecc::decode64_raw(std::vector<std::uint8_t>{}).empty(),
          "64-bit raw empty decode");

    auto raw_broken = raw_encoded;
    raw_broken[9 + 4] ^= 0x10;
    check(ecc::decode64_raw(raw_broken) == raw_expected,
          "64-bit raw single-bit repair");

    raw_broken[9 + 4] ^= 0x10;
    raw_broken[9 + 4] ^= 0x30;
    check_throws([&] { (void)ecc::decode64_raw(raw_broken); },
                 "64-bit raw double-bit rejected");
    check_throws([&] { (void)ecc::decode64_raw(std::vector<std::uint8_t>{0}); },
                 "64-bit raw bad length rejected");

    // Size overflow checks are covered by the C tests; the wrapper only
    // throws when the C helper reports a zero encoded size on overflow.
    if (failures != 0) {
        std::printf("FAIL: %d checks\n", failures);
        return 1;
    }
    std::printf("PASS: C++ wrapper\n");
    return 0;
}
