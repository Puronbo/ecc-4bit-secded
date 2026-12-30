package ecc

import (
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type headerVector struct {
	Mode    string `json:"mode"`
	Input   string `json:"input"`
	Encoded string `json:"encoded"`
	Hash    uint32 `json:"hash"`
	Header  string `json:"header"`
	Wrapped string `json:"wrapped"`
	Decoded string `json:"decoded"`
}

type vectorFile struct {
	Headers []headerVector `json:"headers"`
}

func TestSharedHeaderVectors(t *testing.T) {
	path := filepath.Join("..", "..", "tests", "vectors.json")
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read vectors: %v", err)
	}
	var vf vectorFile
	if err := json.Unmarshal(raw, &vf); err != nil {
		t.Fatalf("parse vectors: %v", err)
	}
	for _, item := range vf.Headers {
		header, err := hex.DecodeString(item.Header)
		if err != nil {
			t.Fatal(err)
		}
		encoded, _ := hex.DecodeString(item.Encoded)
		wrapped, _ := hex.DecodeString(item.Wrapped)
		// HeaderFor with hash matches.
		h, err := HeaderForHash(item.Mode, item.Hash)
		if err != nil {
			t.Fatalf("%s HeaderForHash: %v", item.Mode, err)
		}
		if string(h) != string(header) {
			t.Fatalf("%s header mismatch", item.Mode)
		}
		// AddHeader writes hash 0.
		ah, err := AddHeader(item.Mode, encoded)
		if err != nil {
			t.Fatalf("%s AddHeader: %v", item.Mode, err)
		}
		// wrapped should be header+encoded
		if len(wrapped) != len(header)+len(encoded) {
			t.Fatalf("%s wrapped length", item.Mode)
		}
		for i := range encoded {
			if wrapped[len(header)+i] != encoded[i] {
				t.Fatalf("%s wrapped body", item.Mode)
			}
		}
		// ReadHeader
		mode, body, hash, found, err := ReadHeader(wrapped)
		if err != nil || !found || mode != item.Mode || hash != item.Hash {
			t.Fatalf("%s ReadHeader: mode=%s found=%v hash=%d err=%v", item.Mode, mode, found, hash, err)
		}
		if string(body) != string(encoded) {
			t.Fatalf("%s ReadHeader body", item.Mode)
		}
		// EncodeWithHeader
		ew, err := EncodeWithHeader(item.Mode, mustUnhex(t, item.Input))
		if err != nil {
			t.Fatalf("%s EncodeWithHeader: %v", item.Mode, err)
		}
		// compare body portion
		_, ewBody, _, _, _ := ReadHeader(ew)
		if string(ewBody) != string(encoded) {
			t.Fatalf("%s EncodeWithHeader body", item.Mode)
		}
		// DecodeAuto
		dec, err := DecodeAuto(wrapped, "4")
		if err != nil {
			t.Fatalf("%s %s DecodeAuto: %v", item.Mode, item.Input, err)
		}
		decoded, _ := hex.DecodeString(item.Decoded)
		if string(dec) != string(decoded) {
			t.Fatalf("%s DecodeAuto output", item.Mode)
		}
		_ = ah
	}
}

func mustUnhex(t *testing.T, s string) []byte {
	t.Helper()
	b, err := hex.DecodeString(s)
	if err != nil {
		t.Fatal(err)
	}
	return b
}
