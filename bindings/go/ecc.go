package ecc

// #cgo CFLAGS: -I${SRCDIR}/../../include -I${SRCDIR}/../../src
// #cgo LDFLAGS: ${SRCDIR}/../../src/ecc.c
// #include "ecc.h"
// #include <stdlib.h>
import "C"
import "unsafe"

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
		return C.ecc_encode_buffer(nil, 0, (*C.uchar)(unsafe.Pointer(&output[0]))) == 0 || len(output) == 0
	}
	if len(output) < len(input)*2 {
		return false
	}
	return C.ecc_encode_buffer((*C.uchar)(unsafe.Pointer(&input[0])), C.size_t(len(input)), (*C.uchar)(unsafe.Pointer(&output[0]))) == 0
}

// DecodeBuffer decodes input into output. input length must be even.
func DecodeBuffer(input, output []byte) (badIndex int, ok bool) {
	if len(input) == 0 {
		return 0, C.ecc_decode_buffer(nil, 0, nil, nil) == 0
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
