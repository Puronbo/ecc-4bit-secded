package ecc

import (
	"encoding/hex"
	"encoding/json"
	"os"
	"testing"
)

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

type sharedVectors struct {
	Ecc4 []struct {
		Data int `json:"data"`
		Code int `json:"code"`
	} `json:"ecc4"`
	Buffers struct {
		Ecc4 []struct {
			Name    string `json:"name"`
			Input   string `json:"input"`
			Encoded string `json:"encoded"`
		} `json:"ecc4"`
	} `json:"buffers"`
}

func TestSharedVectors(t *testing.T) {
	raw, err := os.ReadFile("../../tests/vectors.json")
	if err != nil {
		t.Fatalf("read shared vectors: %v", err)
	}
	var vectors sharedVectors
	if err := json.Unmarshal(raw, &vectors); err != nil {
		t.Fatalf("parse shared vectors: %v", err)
	}
	for _, item := range vectors.Ecc4 {
		code := Encode(byte(item.Data))
		if int(code) != item.Code {
			t.Fatalf("encode(%d) = %d, want %d", item.Data, code, item.Code)
		}
		for bit := 0; bit < 8; bit++ {
			data, corrected, pos, ok := Decode(code ^ byte(1<<bit))
			if !ok || int(data) != item.Data || !corrected || pos != bit+1 {
				t.Fatalf("single-bit correction failed for %d bit %d", item.Data, bit)
			}
		}
	}
	for _, item := range vectors.Buffers.Ecc4 {
		input, err := hex.DecodeString(item.Input)
		if err != nil {
			t.Fatalf("%s input hex: %v", item.Name, err)
		}
		want, err := hex.DecodeString(item.Encoded)
		if err != nil {
			t.Fatalf("%s encoded hex: %v", item.Name, err)
		}
		got := make([]byte, len(input)*2)
		if len(input) > 0 && !EncodeBuffer(input, got) {
			t.Fatalf("%s encode failed", item.Name)
		}
		if hex.EncodeToString(got) != hex.EncodeToString(want) {
			t.Fatalf("%s encoded = %x, want %x", item.Name, got, want)
		}
		decoded := make([]byte, len(input))
		if len(input) > 0 {
			if _, ok := DecodeBuffer(got, decoded); !ok {
				t.Fatalf("%s decode failed", item.Name)
			}
		}
		if hex.EncodeToString(decoded) != hex.EncodeToString(input) {
			t.Fatalf("%s decoded = %x, want %x", item.Name, decoded, input)
		}
	}
}
