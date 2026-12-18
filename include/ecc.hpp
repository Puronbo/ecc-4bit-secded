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

struct decode_stats {
    std::size_t bytes;
    std::size_t corrected_bits;
    std::size_t uncorrectable;
};

struct decode_result {
    std::vector<std::uint8_t> data;
    decode_stats stats;
};

inline decode_result decode_with_stats(
    const std::vector<std::uint8_t> &input) {
    decode_result result;
    result.stats.bytes = 0;
    result.stats.corrected_bits = 0;
    result.stats.uncorrectable = 0;
    if (input.empty()) {
        return result;
    }
    if (input.size() % 2u != 0) {
        throw error("4-bit encoded length must be even");
    }
    result.data.resize(input.size() / 2u);
    std::size_t bad = 0;
    ecc_decode_stats stats;
    if (ecc_decode_buffer_stats(input.data(), input.size(), result.data.data(),
                                &bad, &stats) != 0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    result.stats.bytes = stats.bytes;
    result.stats.corrected_bits = stats.corrected_bits;
    result.stats.uncorrectable = stats.uncorrectable;
    return result;
}

inline decode_result decode64_with_stats(
    const std::vector<std::uint8_t> &input) {
    decode_result result;
    result.stats.bytes = 0;
    result.stats.corrected_bits = 0;
    result.stats.uncorrectable = 0;
    if (input.empty() || input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit encoded length must be a nonzero multiple of 9");
    }
    std::size_t capacity = ecc64_decoded_capacity(input.size());
    result.data.resize(capacity > 0 ? capacity : 1u);
    std::size_t written = 0;
    std::size_t bad = 0;
    ecc_decode_stats stats;
    if (ecc64_decode_buffer_stats(input.data(), input.size(), result.data.data(),
                                  &written, &bad, &stats) != 0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    result.data.resize(written);
    result.stats.bytes = stats.bytes;
    result.stats.corrected_bits = stats.corrected_bits;
    result.stats.uncorrectable = stats.uncorrectable;
    return result;
}

inline decode_result decode64_raw_with_stats(
    const std::vector<std::uint8_t> &input) {
    decode_result result;
    result.stats.bytes = 0;
    result.stats.corrected_bits = 0;
    result.stats.uncorrectable = 0;
    if (input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit raw encoded length must be a multiple of 9");
    }
    if (input.empty()) {
        return result;
    }
    std::size_t capacity = ecc64_raw_decoded_capacity(input.size());
    if (capacity == 0) {
        throw error("invalid 64-bit raw encoded buffer");
    }
    result.data.resize(capacity);
    std::size_t written = 0;
    std::size_t bad = 0;
    ecc_decode_stats stats;
    if (ecc64_decode_buffer_raw_stats(input.data(), input.size(),
                                      result.data.data(), &written, &bad,
                                      &stats) != 0) {
        throw error("uncorrectable error at output byte " +
                        std::to_string(bad),
                    bad);
    }
    result.data.resize(written);
    result.stats.bytes = stats.bytes;
    result.stats.corrected_bits = stats.corrected_bits;
    result.stats.uncorrectable = stats.uncorrectable;
    return result;
}

inline std::vector<std::uint8_t> repair(
    const std::vector<std::uint8_t> &input) {
    if (input.empty()) {
        return {};
    }
    if (input.size() % 2u != 0) {
        throw error("4-bit encoded length must be even");
    }
    std::vector<std::uint8_t> output(input.size());
    std::size_t bad = 0;
    if (ecc_repair_buffer(input.data(), input.size(), output.data(), &bad,
                          NULL, NULL, NULL) != ECC_OK) {
        throw error("repair failed at encoded byte " + std::to_string(bad),
                    bad);
    }
    return output;
}

inline std::vector<std::uint8_t> repair64(
    const std::vector<std::uint8_t> &input) {
    if (input.empty() || input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit encoded length must be a nonzero multiple of 9");
    }
    std::vector<std::uint8_t> output(input.size());
    std::size_t bad = 0;
    if (ecc64_repair_buffer(input.data(), input.size(), output.data(), &bad,
                            NULL, NULL, NULL) != ECC_OK) {
        throw error("repair failed at encoded byte " + std::to_string(bad),
                    bad);
    }
    return output;
}

inline std::vector<std::uint8_t> repair64_raw(
    const std::vector<std::uint8_t> &input) {
    if (input.size() % ECC64_CODE_BYTES != 0) {
        throw error("64-bit raw encoded length must be a multiple of 9");
    }
    if (input.empty()) {
        return {};
    }
    std::vector<std::uint8_t> output(input.size());
    std::size_t bad = 0;
    if (ecc64_repair_buffer_raw(input.data(), input.size(), output.data(),
                                &bad, NULL, NULL, NULL) != ECC_OK) {
        throw error("repair failed at encoded byte " + std::to_string(bad),
                    bad);
    }
    return output;
}

inline ecc_file_mode file_mode_from_name(const std::string &mode) {
    if (mode == "4") return ECC_FILE_4;
    if (mode == "64") return ECC_FILE_64;
    if (mode == "64raw") return ECC_FILE_64RAW;
    throw error("unknown mode");
}

inline std::string file_mode_name(ecc_file_mode mode) {
    if (mode == ECC_FILE_4) return "4";
    if (mode == ECC_FILE_64) return "64";
    if (mode == ECC_FILE_64RAW) return "64raw";
    throw error("unknown mode");
}

inline std::vector<std::uint8_t> header_for(const std::string &mode) {
    std::vector<std::uint8_t> header(ECC_HEADER_SIZE);
    if (ecc_header_write(header.data(), file_mode_from_name(mode)) != ECC_OK) {
        throw error("header write failed");
    }
    return header;
}

inline std::vector<std::uint8_t> add_header(
    const std::string &mode, const std::vector<std::uint8_t> &data) {
    std::vector<std::uint8_t> header = header_for(mode);
    header.insert(header.end(), data.begin(), data.end());
    return header;
}

struct file_header {
    std::string mode;
    std::size_t version;
    std::vector<std::uint8_t> data;
};

inline bool read_header(const std::vector<std::uint8_t> &input,
                        file_header &out) {
    int result = ecc_header_read(input.empty() ? NULL : input.data(),
                                 input.size());
    if (result == ECC_ERROR_BAD_HEADER_VERSION) {
        throw error("bad header version");
    }
    if (result == ECC_ERROR_BAD_HEADER_MODE) {
        throw error("bad header mode");
    }
    if (result <= 0) {
        return false;
    }
    out.mode = file_mode_name(static_cast<ecc_file_mode>(result));
    out.version = 1;
    out.data.assign(input.begin() + ECC_HEADER_SIZE, input.end());
    return true;
}

inline std::vector<std::uint8_t> encode_with_header(
    const std::string &mode, const std::vector<std::uint8_t> &input) {
    if (mode == "4") return add_header(mode, encode(input));
    if (mode == "64") return add_header(mode, encode64(input));
    if (mode == "64raw") return add_header(mode, encode64_raw(input));
    throw error("unknown mode");
}

inline std::vector<std::uint8_t> decode_auto(
    const std::vector<std::uint8_t> &input, const std::string &fallback) {
    file_header header;
    std::string mode = fallback;
    std::vector<std::uint8_t> payload = input;
    if (read_header(input, header)) {
        mode = header.mode;
        payload = header.data;
    }
    if (mode == "4") return decode(payload);
    if (mode == "64") return decode64(payload);
    if (mode == "64raw") return decode64_raw(payload);
    throw error("unknown mode");
}

} // namespace ecc

#endif
