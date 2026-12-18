import { decodeMode, detectMode, encodeMode, repairMode } from './codec-utils.js';

self.onmessage = (event) => {
  const { id, action, mode, bytes } = event.data;
  try {
    const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    let result;
    if (action === 'encode') {
      const data = encodeMode(mode, input);
      result = {
        data,
        stats: { bytes: data.length, correctedBits: 0, uncorrectable: 0 },
        corrections: [],
        payloadBlocks: 0,
        mode,
      };
    } else {
      let m = mode;
      let detected = false;
      if (m === 'auto') {
        m = detectMode(input).mode;
        detected = true;
      }
      if (action === 'decode') {
        result = { ...decodeMode(m, input), mode: m, detected };
      } else if (action === 'check') {
        const decoded = decodeMode(m, input);
        result = {
          data: new Uint8Array(0),
          stats: decoded.stats,
          corrections: decoded.corrections,
          payloadBlocks: decoded.payloadBlocks,
          mode: m,
          detected,
        };
      } else if (action === 'repair') {
        const repaired = repairMode(m, input);
        result = {
          data: repaired.data,
          stats: { ...repaired.stats, bytes: repaired.data.length },
          corrections: repaired.corrections,
          payloadBlocks: repaired.payloadBlocks,
          mode: m,
          detected,
        };
      } else {
        throw new Error('unknown action');
      }
    }
    self.postMessage({ id, ok: true, ...result }, [result.data.buffer]);
  } catch (err) {
    self.postMessage({ id, ok: false, error: err.message });
  }
};
