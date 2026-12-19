import {
  ECC4_ENCODE, decode4, encode, decode, decodeWithStats, encode64Value,
  decode64Value, encode64, decode64, decode64WithStats, encode64Raw,
  decode64Raw, decode64RawWithStats, encodeStream, decodeStream,
  HEADER_SIZE, addHeader, readHeader, headerFor,
} from './ecc.js';

const input: Uint8Array = new Uint8Array([0x68, 0x65, 0x6c, 0x6c, 0x6f]);

const code: number = ECC4_ENCODE[5];
const single = decode4(code);
if (single !== null) {
  const data: number = single.data;
  const corrected: boolean = single.corrected;
  const pos: number = single.pos;
  void data;
  void corrected;
  void pos;
}

const enc4: Uint8Array = encode(input);
const dec4: Uint8Array = decode(enc4);
const stats4 = decodeWithStats(enc4);
const bytes: number = stats4.stats.bytes;
const correctedBits: number = stats4.stats.correctedBits;
const uncorrectable: number = stats4.stats.uncorrectable;
const firstCodeword: number = stats4.corrections[0].codeword;
const firstBit: number = stats4.corrections[0].bit;
void dec4;
void bytes;
void correctedBits;
void uncorrectable;
void firstCodeword;
void firstBit;

const valueCode: Uint8Array = encode64Value(0x0123456789abcdefn);
const value: bigint | null = decode64Value(valueCode);
void value;

const enc64: Uint8Array = encode64(input);
const dec64: Uint8Array = decode64(enc64);
const stats64 = decode64WithStats(enc64);
const encRaw: Uint8Array = encode64Raw(input);
const decRaw: Uint8Array = decode64Raw(encRaw);
const statsRaw = decode64RawWithStats(encRaw);
void dec64;
void stats64;
void decRaw;
void statsRaw;

const encStream: TransformStream<Uint8Array, Uint8Array> = encodeStream();
const decStream: TransformStream<Uint8Array, Uint8Array> = decodeStream();
void encStream;
void decStream;

const headerSize: number = HEADER_SIZE;
const headerBytes: Uint8Array = headerFor('64');
const withHeader: Uint8Array = addHeader('4', enc4);
const parsedHeader = readHeader(withHeader);
if (parsedHeader !== null) {
  const headerMode: '4' | '64' | '64raw' = parsedHeader.mode;
  const headerVersion: number = parsedHeader.version;
  const payload: Uint8Array = parsedHeader.data;
  void headerMode;
  void headerVersion;
  void payload;
}
void headerSize;
void headerBytes;
