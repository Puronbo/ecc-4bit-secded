export declare const ECC4_ENCODE: Uint8Array;

export interface Decode4Result {
  data: number;
  corrected: boolean;
  pos: number;
}

export interface Correction {
  /** 0-based codeword index. */
  codeword: number;
  /** 1-based bit position inside the codeword. */
  bit: number;
}

export interface DecodeStats {
  bytes: number;
  correctedBits: number;
  uncorrectable: number;
}

export interface DecodeResult {
  data: Uint8Array;
  stats: DecodeStats;
  corrections: Correction[];
}

export declare function decode4(code: number): Decode4Result | null;

export declare function encode(input: Uint8Array): Uint8Array;
export declare function decode(input: Uint8Array): Uint8Array;
export declare function decodeWithStats(input: Uint8Array): DecodeResult;

export declare function encode64Value(value: bigint): Uint8Array;
export declare function decode64Value(bytes: Uint8Array): bigint | null;

export declare function encode64(input: Uint8Array): Uint8Array;
export declare function decode64(input: Uint8Array): Uint8Array;
export declare function decode64WithStats(input: Uint8Array): DecodeResult;

export declare function encode64Raw(input: Uint8Array): Uint8Array;
export declare function decode64Raw(input: Uint8Array): Uint8Array;
export declare function decode64RawWithStats(input: Uint8Array): DecodeResult;

export declare function encodeStream(): TransformStream<Uint8Array, Uint8Array>;
export declare function decodeStream(): TransformStream<Uint8Array, Uint8Array>;
