package ecc

// #cgo CFLAGS: -I${SRCDIR}/../../include -I${SRCDIR}/../../src
// #include "ecc.h"
// #include <stdlib.h>
import "C"
import (
	"errors"
	"unsafe"
)

// HeaderSize is the size of the ECCF file header in bytes.
const HeaderSize = 6

// File header mode names.
const (
	Mode4     = "4"
	Mode64    = "64"
	Mode64Raw = "64raw"
)

// Header errors.
var (
	ErrBadHeaderVersion = errors.New("bad header version")
	ErrBadHeaderMode    = errors.New("bad header mode")
	ErrUnknownMode      = errors.New("unknown mode")
)

// Stats holds decode statistics.
type Stats struct {
	Bytes         uint64
	CorrectedBits uint64
	Uncorrectable uint64
}

func statsFromC(s C.ecc_decode_stats) Stats {
	return Stats{
		Bytes:         uint64(s.bytes),
		CorrectedBits: uint64(s.corrected_bits),
		Uncorrectable: uint64(s.uncorrectable),
	}
}

// Encode encodes the low 4 bits of data into one 8-bit codeword.
func Encode(data byte) byte {
	return byte(C.ecc_encode(C.uchar(data)))
}

// Decode decodes one 8-bit codeword.
func Decode(codeword byte) (data byte, corrected bool, pos int, ok bool) {
	var d C.uchar
	var c, p C.int
	if C.ecc_decode(C.uchar(codeword), &d, &c, &p) != 0 {
		return 0, false, 0, false
	}
	return byte(d), c != 0, int(p), true
}

// EncodeBuffer encodes input into output. output must have len(input)*2 bytes.
func EncodeBuffer(input, output []byte) bool {
	if len(input) == 0 {
		if len(output) == 0 {
			return true
		}
		return C.ecc_encode_buffer(nil, 0, (*C.uchar)(unsafe.Pointer(&output[0]))) == 0
	}
	if len(output) < len(input)*2 {
		return false
	}
	return C.ecc_encode_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0]))) == 0
}

// DecodeBuffer decodes input into output. input length must be even.
func DecodeBuffer(input, output []byte) (badIndex int, ok bool) {
	if len(input) == 0 {
		return 0, true
	}
	if len(output) < len(input)/2 {
		return 0, false
	}
	var bad C.size_t
	if C.ecc_decode_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &bad) != 0 {
		return int(bad), false
	}
	return int(bad), true
}

// EncodeBytes encodes bytes with the 4-bit code.
func EncodeBytes(input []byte) ([]byte, bool) {
	output := make([]byte, len(input)*2)
	if !EncodeBuffer(input, output) {
		return nil, false
	}
	return output, true
}

// DecodeBytes decodes 4-bit encoded bytes.
func DecodeBytes(input []byte) ([]byte, int, bool) {
	if len(input)%2 != 0 {
		return nil, 0, false
	}
	if len(input) == 0 {
		return []byte{}, 0, true
	}
	output := make([]byte, len(input)/2)
	bad, ok := DecodeBuffer(input, output)
	if !ok {
		return nil, bad, false
	}
	return output, bad, true
}

// DecodeBytesStats decodes 4-bit encoded bytes and returns stats.
func DecodeBytesStats(input []byte) ([]byte, Stats, int, bool) {
	if len(input)%2 != 0 {
		return nil, Stats{}, 0, false
	}
	if len(input) == 0 {
		return []byte{}, Stats{}, 0, true
	}
	output := make([]byte, len(input)/2)
	var bad C.size_t
	var stats C.ecc_decode_stats
	if C.ecc_decode_buffer_stats((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &bad, &stats) != 0 {
		return nil, statsFromC(stats), int(bad), false
	}
	return output, statsFromC(stats), int(bad), true
}

// EncodeBytes64 encodes bytes with the 64-bit code and length word.
func EncodeBytes64(input []byte) ([]byte, bool) {
	size := int(C.ecc64_encoded_size(C.size_t(len(input))))
	if size == 0 && len(input) != 0 {
		return nil, false
	}
	output := make([]byte, size)
	var in *C.uchar
	if len(input) > 0 {
		in = (*C.uchar)(unsafe.Pointer(&input[0]))
	}
	if C.ecc64_encode_buffer(in, C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0]))) != 0 {
		return nil, false
	}
	return output, true
}

// DecodeBytes64 decodes 64-bit encoded bytes.
func DecodeBytes64(input []byte) ([]byte, int, bool) {
	if len(input) == 0 || len(input)%9 != 0 {
		return nil, 0, false
	}
	capacity := int(C.ecc64_decoded_capacity(C.size_t(len(input))))
	if capacity == 0 {
		return nil, 0, false
	}
	output := make([]byte, capacity)
	written := C.size_t(0)
	bad := C.size_t(0)
	if C.ecc64_decode_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &written, &bad) != 0 {
		return nil, int(bad), false
	}
	return output[:int(written)], int(bad), true
}

// DecodeBytes64Stats decodes 64-bit encoded bytes and returns stats.
func DecodeBytes64Stats(input []byte) ([]byte, Stats, int, bool) {
	if len(input) == 0 || len(input)%9 != 0 {
		return nil, Stats{}, 0, false
	}
	capacity := int(C.ecc64_decoded_capacity(C.size_t(len(input))))
	if capacity == 0 {
		return nil, Stats{}, 0, false
	}
	output := make([]byte, capacity)
	written := C.size_t(0)
	bad := C.size_t(0)
	var stats C.ecc_decode_stats
	if C.ecc64_decode_buffer_stats((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &written, &bad, &stats) != 0 {
		return nil, statsFromC(stats), int(bad), false
	}
	return output[:int(written)], statsFromC(stats), int(bad), true
}

// EncodeBytes64Raw encodes bytes with the 64-bit raw format.
func EncodeBytes64Raw(input []byte) ([]byte, bool) {
	size := int(C.ecc64_raw_encoded_size(C.size_t(len(input))))
	if size == 0 && len(input) != 0 {
		return nil, false
	}
	if size == 0 {
		return []byte{}, true
	}
	output := make([]byte, size)
	if C.ecc64_encode_buffer_raw((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0]))) != 0 {
		return nil, false
	}
	return output, true
}

// DecodeBytes64Raw decodes 64-bit raw encoded bytes.
func DecodeBytes64Raw(input []byte) ([]byte, int, bool) {
	if len(input)%9 != 0 {
		return nil, 0, false
	}
	if len(input) == 0 {
		return []byte{}, 0, true
	}
	capacity := int(C.ecc64_raw_decoded_capacity(C.size_t(len(input))))
	if capacity == 0 {
		return nil, 0, false
	}
	output := make([]byte, capacity)
	written := C.size_t(0)
	bad := C.size_t(0)
	if C.ecc64_decode_buffer_raw((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &written, &bad) != 0 {
		return nil, int(bad), false
	}
	return output[:int(written)], int(bad), true
}

// DecodeBytes64RawStats decodes raw 64-bit bytes and returns stats.
func DecodeBytes64RawStats(input []byte) ([]byte, Stats, int, bool) {
	if len(input)%9 != 0 {
		return nil, Stats{}, 0, false
	}
	if len(input) == 0 {
		return []byte{}, Stats{}, 0, true
	}
	capacity := int(C.ecc64_raw_decoded_capacity(C.size_t(len(input))))
	if capacity == 0 {
		return nil, Stats{}, 0, false
	}
	output := make([]byte, capacity)
	written := C.size_t(0)
	bad := C.size_t(0)
	var stats C.ecc_decode_stats
	if C.ecc64_decode_buffer_raw_stats((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &written, &bad, &stats) != 0 {
		return nil, statsFromC(stats), int(bad), false
	}
	return output[:int(written)], statsFromC(stats), int(bad), true
}

// RepairBytes repairs one-bit errors in 4-bit encoded bytes.
func RepairBytes(input []byte) ([]byte, int, Stats, bool) {
	if len(input)%2 != 0 {
		return nil, 0, Stats{}, false
	}
	if len(input) == 0 {
		return []byte{}, 0, Stats{}, true
	}
	output := make([]byte, len(input))
	var bad C.size_t
	var stats C.ecc_decode_stats
	if C.ecc_repair_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &bad, &stats, nil, nil) != 0 {
		return nil, int(bad), statsFromC(stats), false
	}
	return output, int(bad), statsFromC(stats), true
}

// RepairBytes64 repairs one-bit errors in 64-bit encoded bytes.
func RepairBytes64(input []byte) ([]byte, int, Stats, bool) {
	if len(input) == 0 || len(input)%9 != 0 {
		return nil, 0, Stats{}, false
	}
	output := make([]byte, len(input))
	var bad C.size_t
	var stats C.ecc_decode_stats
	if C.ecc64_repair_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &bad, &stats, nil, nil) != 0 {
		return nil, int(bad), statsFromC(stats), false
	}
	return output, int(bad), statsFromC(stats), true
}

// RepairBytes64Raw repairs one-bit errors in raw 64-bit encoded bytes.
func RepairBytes64Raw(input []byte) ([]byte, int, Stats, bool) {
	if len(input)%9 != 0 {
		return nil, 0, Stats{}, false
	}
	if len(input) == 0 {
		return []byte{}, 0, Stats{}, true
	}
	output := make([]byte, len(input))
	var bad C.size_t
	var stats C.ecc_decode_stats
	if C.ecc64_repair_buffer_raw((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0])), &bad, &stats, nil, nil) != 0 {
		return nil, int(bad), statsFromC(stats), false
	}
	return output, int(bad), statsFromC(stats), true
}

func fileMode(mode string) (C.ecc_file_mode, bool) {
	switch mode {
	case Mode4:
		return C.ECC_FILE_4, true
	case Mode64:
		return C.ECC_FILE_64, true
	case Mode64Raw:
		return C.ECC_FILE_64RAW, true
	default:
		return C.ECC_FILE_NONE, false
	}
}

// HeaderFor returns the 6-byte ECCF header for mode.
func HeaderFor(mode string) ([]byte, error) {
	fileMode, ok := fileMode(mode)
	if !ok {
		return nil, ErrUnknownMode
	}
	var buf [HeaderSize]C.uchar
	if C.ecc_header_write(&buf[0], fileMode) != 0 {
		return nil, ErrUnknownMode
	}
	out := make([]byte, HeaderSize)
	for i := 0; i < HeaderSize; i++ {
		out[i] = byte(buf[i])
	}
	return out, nil
}

// AddHeader puts the mode header before encoded data.
func AddHeader(mode string, data []byte) ([]byte, error) {
	header, err := HeaderFor(mode)
	if err != nil {
		return nil, err
	}
	out := make([]byte, 0, len(header)+len(data))
	out = append(out, header...)
	out = append(out, data...)
	return out, nil
}

// ReadHeader reads an ECCF header from data.
// It returns found=false when data has no header.
func ReadHeader(data []byte) (mode string, payload []byte, found bool, err error) {
	if len(data) < HeaderSize {
		return "", data, false, nil
	}
	result := C.ecc_header_read((*C.uchar)(unsafe.Pointer(&data[0])), C.size_t(len(data)))
	switch result {
	case C.ECC_ERROR_BAD_HEADER_VERSION:
		return "", data, false, ErrBadHeaderVersion
	case C.ECC_ERROR_BAD_HEADER_MODE:
		return "", data, false, ErrBadHeaderMode
	case C.ECC_FILE_NONE:
		return "", data, false, nil
	}
	payload = make([]byte, len(data)-HeaderSize)
	copy(payload, data[HeaderSize:])
	switch result {
	case C.ECC_FILE_4:
		mode = Mode4
	case C.ECC_FILE_64:
		mode = Mode64
	case C.ECC_FILE_64RAW:
		mode = Mode64Raw
	default:
		return "", data, false, nil
	}
	return mode, payload, true, nil
}

// EncodeWithHeader encodes data with mode and adds the ECCF header.
func EncodeWithHeader(mode string, data []byte) ([]byte, error) {
	var encoded []byte
	var ok bool
	switch mode {
	case Mode4:
		encoded, ok = EncodeBytes(data)
	case Mode64:
		encoded, ok = EncodeBytes64(data)
	case Mode64Raw:
		encoded, ok = EncodeBytes64Raw(data)
	default:
		return nil, ErrUnknownMode
	}
	if !ok {
		return nil, errors.New("encode failed")
	}
	return AddHeader(mode, encoded)
}

// DecodeAuto decodes data with its header mode, or fallback when there is no
// header.
func DecodeAuto(data []byte, fallback string) ([]byte, error) {
	mode, payload, found, err := ReadHeader(data)
	if err != nil {
		return nil, err
	}
	if !found {
		mode = fallback
		payload = data
	}
	switch mode {
	case Mode4:
		out, _, ok := DecodeBytes(payload)
		if !ok {
			return nil, errors.New("decode failed")
		}
		return out, nil
	case Mode64:
		out, _, ok := DecodeBytes64(payload)
		if !ok {
			return nil, errors.New("decode failed")
		}
		return out, nil
	case Mode64Raw:
		out, _, ok := DecodeBytes64Raw(payload)
		if !ok {
			return nil, errors.New("decode failed")
		}
		return out, nil
	default:
		return nil, ErrUnknownMode
	}
}
