package ecc

import "testing"

func TestRoundTrip(t *testing.T) {
	input := []byte{0x00, 0x0f, 0xa5, 0x5a}
	encoded := make([]byte, len(input)*2)
	if !EncodeBuffer(input, encoded) {
		t.Fatal("encode failed")
	}
	decoded := make([]byte, len(input))
	if _, ok := DecodeBuffer(encoded, decoded); !ok {
		t.Fatal("decode failed")
	}
	for i := range input {
		if input[i] != decoded[i] {
			t.Fatalf("mismatch at %d", i)
		}
	}
}

func TestSingleBit(t *testing.T) {
	code := Encode(0x0a)
	for bit := 0; bit < 8; bit++ {
		bad := code ^ byte(1<<bit)
		data, corrected, pos, ok := Decode(bad)
		if !ok || data != 0x0a || !corrected || pos != bit+1 {
			t.Fatalf("bit %d failed", bit)
		}
	}
}
