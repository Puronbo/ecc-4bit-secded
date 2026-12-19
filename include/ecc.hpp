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

inline std::vector<std::uint8_t> encode64_raw_len(
    const std::vector<std::uint8_t> &input) {
    std::vector<std::uint8_t> combined(8 + input.size());
    std::size_t v = input.size();
    for (int i = 0; i < 8; i++) { combined[i] = v & 0xff; v >>= 8; }
    std::copy(input.begin(), input.end(), combined.begin() + 8);
    return encode64_raw(combined);
}

inline std::vector<std::uint8_t> decode64_raw_len(
    const std::vector<std::uint8_t> &input) {
    std::vector<std::uint8_t> raw = decode64_raw(input);
    if (raw.size() < 8) throw error("bad length");
    std::size_t L = 0;
    for (int i = 7; i >= 0; i--) L = L * 256 + raw[i];
    if (L > raw.size() - 8) throw error("bad length");
    return std::vector<std::uint8_t>(raw.begin() + 8, raw.begin() + 8 + L);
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

inline decode_result decode64_raw_len_with_stats(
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
    auto raw = decode64_raw_with_stats(input);
    if (raw.data.size() < 8) throw error("bad length");
    std::size_t L = 0;
    for (int i = 7; i >= 0; i--) L = L * 256 + raw.data[i];
    if (L > raw.data.size() - 8) throw error("bad length");
    result.data.assign(raw.data.begin() + 8, raw.data.begin() + 8 + L);
    result.stats = raw.stats;
    result.stats.bytes = L;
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

inline std::vector<std::uint8_t> repair64_raw_len(
    const std::vector<std::uint8_t> &input) {
    return repair64_raw(input);
}

inline ecc_file_mode file_mode_from_name(const std::string &mode) {
    if (mode == "4") return ECC_FILE_4;
    if (mode == "64") return ECC_FILE_64;
    if (mode == "64raw") return ECC_FILE_64RAW;
    if (mode == "64rawlen") return ECC_FILE_64RAWLEN;
    throw error("unknown mode");
}

inline std::string file_mode_name(ecc_file_mode mode) {
    if (mode == ECC_FILE_4) return "4";
    if (mode == ECC_FILE_64) return "64";
    if (mode == ECC_FILE_64RAW) return "64raw";
    if (mode == ECC_FILE_64RAWLEN) return "64rawlen";
    throw error("unknown mode");
}

inline std::vector<std::uint8_t> header_for(const std::string &mode) {
    std::vector<std::uint8_t> header(ECC_HEADER_SIZE);
    if (ecc_header_write(header.data(), file_mode_from_name(mode), 0) != ECC_OK) {
        throw error("header write failed");
    }
    return header;
}

inline std::vector<std::uint8_t> add_header(
    const std::string &mode, const std::vector<std::uint8_t> &data) {
    std::vector<std::uint8_t> header(ECC_HEADER_SIZE);
    if (ecc_header_write(header.data(), file_mode_from_name(mode), 0) !=
        ECC_OK) {
        throw error("header write failed");
    }
    header.insert(header.end(), data.begin(), data.end());
    return header;
}

struct file_header {
    std::string mode;
    std::size_t version;
    std::uint32_t hash;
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
    int version = ecc_header_read_version(input.empty() ? NULL : input.data(),
                                          input.size());
    std::size_t offset = (version == 1) ? 6u : ECC_HEADER_SIZE;
    out.mode = file_mode_name(static_cast<ecc_file_mode>(result));
    out.version = (version > 0) ? version : 1;
    out.hash = ecc_header_read_hash(input.empty() ? NULL : input.data(),
                                   input.size());
    out.data.assign(input.begin() + offset, input.end());
    return true;
}

inline std::vector<std::uint8_t> encode_with_header(
    const std::string &mode, const std::vector<std::uint8_t> &input) {
    std::vector<std::uint8_t> encoded;
    if (mode == "4") encoded = encode(input);
    else if (mode == "64") encoded = encode64(input);
    else if (mode == "64raw") encoded = encode64_raw(input);
    else if (mode == "64rawlen") {
        // length-prefixed: store 8-byte length before payload
        std::vector<std::uint8_t> combined(8 + input.size());
        std::size_t v = input.size();
        for (int i = 0; i < 8; i++) { combined[i] = v & 0xff; v >>= 8; }
        std::copy(input.begin(), input.end(), combined.begin() + 8);
        encoded = encode64_raw(combined);
    }
    else throw error("unknown mode");
    std::vector<std::uint8_t> hash_input = input;
    if (mode == "64raw") {
        std::size_t pad = (8 - (input.size() % 8)) % 8;
        hash_input.insert(hash_input.end(), pad, 0);
    }
    std::uint32_t hash = ecc_crc32(hash_input.empty() ? nullptr : hash_input.data(),
                                   hash_input.size());
    std::vector<std::uint8_t> header(ECC_HEADER_SIZE);
    if (ecc_header_write(header.data(), file_mode_from_name(mode), hash) !=
        ECC_OK) {
        throw error("header write failed");
    }
    header.insert(header.end(), encoded.begin(), encoded.end());
    return header;
}

inline std::vector<std::uint8_t> decode_auto(
    const std::vector<std::uint8_t> &input, const std::string &fallback) {
    file_header header;
    std::string mode = fallback;
    std::vector<std::uint8_t> payload = input;
    bool has_header = read_header(input, header);
    if (has_header) {
        mode = header.mode;
        payload = header.data;
    }
    std::vector<std::uint8_t> decoded;
    if (mode == "4") decoded = decode(payload);
    else if (mode == "64") decoded = decode64(payload);
    else if (mode == "64raw") decoded = decode64_raw(payload);
    else if (mode == "64rawlen") {
        std::vector<std::uint8_t> raw = decode64_raw(payload);
        if (raw.size() < 8) throw error("bad length");
        std::size_t L = 0;
        for (int i = 7; i >= 0; i--) L = L * 256 + raw[i];
        if (L > raw.size() - 8) throw error("bad length");
        decoded.assign(raw.begin() + 8, raw.begin() + 8 + L);
    }
    else throw error("unknown mode");
    if (has_header && header.version >= 2 && header.hash != 0) {
        std::uint32_t calc = ecc_crc32(decoded.empty() ? nullptr : decoded.data(),
                                      decoded.size());
        if (calc != header.hash) {
            throw error("bad content hash");
        }
    }
    return decoded;
}

} // namespace ecc

#endif
