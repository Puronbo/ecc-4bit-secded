package ecc

import (
	"bytes"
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

func TestBytesStatsRepairAndHeader(t *testing.T) {
	payload := []byte("hello stats")
	cases := []struct {
		mode   string
		encode func([]byte) ([]byte, bool)
		decode func([]byte) ([]byte, Stats, int, bool)
		repair func([]byte) ([]byte, int, Stats, bool)
		padded bool
	}{
		{Mode4, EncodeBytes, DecodeBytesStats, RepairBytes, false},
		{Mode64, EncodeBytes64, DecodeBytes64Stats, RepairBytes64, false},
		{Mode64Raw, EncodeBytes64Raw, DecodeBytes64RawStats, RepairBytes64Raw, true},
	}
	for _, c := range cases {
		encoded, ok := c.encode(payload)
		if !ok {
			t.Fatalf("%s encode failed", c.mode)
		}
		want := append([]byte{}, payload...)
		if c.padded {
			want = append(want, make([]byte, (8-len(payload)%8)%8)...)
		}
		decoded, stats, _, ok := c.decode(encoded)
		if !ok || !bytes.Equal(decoded, want) || stats.Bytes != uint64(len(want)) || stats.CorrectedBits != 0 || stats.Uncorrectable != 0 {
			t.Fatalf("%s decode/stats failed: %+v", c.mode, stats)
		}
		broken := append([]byte{}, encoded...)
		broken[0] ^= 0x01
		fixed, _, repairStats, ok := c.repair(broken)
		if !ok || !bytes.Equal(fixed, encoded) || repairStats.CorrectedBits != 1 {
			t.Fatalf("%s repair failed", c.mode)
		}
		broken[0] ^= 0x01
		broken[0] ^= 0x03
		if _, _, _, ok := c.repair(broken); ok {
			t.Fatalf("%s double-bit repair was not rejected", c.mode)
		}

		wrapped, err := EncodeWithHeader(c.mode, payload)
		if err != nil {
			t.Fatalf("%s EncodeWithHeader: %v", c.mode, err)
		}
		if !bytes.Equal(wrapped, append(mustHeader(t, c.mode), encoded...)) {
			t.Fatalf("%s header wrap mismatch", c.mode)
		}
		mode, body, found, err := ReadHeader(wrapped)
		if err != nil || !found || mode != c.mode || !bytes.Equal(body, encoded) {
			t.Fatalf("%s ReadHeader failed: mode=%s found=%v err=%v", c.mode, mode, found, err)
		}
		decodedAuto, err := DecodeAuto(wrapped, Mode4)
		if err != nil || !bytes.Equal(decodedAuto, want) {
			t.Fatalf("%s DecodeAuto failed: %v", c.mode, err)
		}
	}

	header4, err := HeaderFor(Mode4)
	if err != nil || !bytes.Equal(header4, []byte{0x45, 0x43, 0x43, 0x46, 0x01, 0x34}) {
		t.Fatalf("HeaderFor 4-bit = %x, %v", header4, err)
	}
	if _, err := HeaderFor("bad"); err != ErrUnknownMode {
		t.Fatalf("bad mode accepted: %v", err)
	}
	if _, _, found, err := ReadHeader([]byte("hello")); err != nil || found {
		t.Fatalf("raw data has header: found=%v err=%v", found, err)
	}
	badVersion := append([]byte{}, header4...)
	badVersion[4] = 2
	if _, _, _, err := ReadHeader(badVersion); err != ErrBadHeaderVersion {
		t.Fatalf("bad version error = %v", err)
	}
	badMode := append([]byte{}, header4...)
	badMode[5] = 0x39
	if _, _, _, err := ReadHeader(badMode); err != ErrBadHeaderMode {
		t.Fatalf("bad mode error = %v", err)
	}
}

func mustHeader(t *testing.T, mode string) []byte {
	t.Helper()
	header, err := HeaderFor(mode)
	if err != nil {
		t.Fatalf("HeaderFor(%s): %v", mode, err)
	}
	return header
}
