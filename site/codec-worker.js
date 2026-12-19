import { createStreamJob, initWasm, runJob } from './codec-jobs.js';

const streams = new Map();
const codecReady = initWasm();

self.onmessage = async (event) => {
  const msg = event.data;
  const { id, type } = msg;
  try {
    await codecReady;
    if (type === 'start') {
      streams.set(msg.streamId, createStreamJob(msg.mode, msg.action, msg.header));
      self.postMessage({ id, ok: true, type: 'started' });
      return;
    }
    if (type === 'chunk') {
      const job = streams.get(msg.streamId);
      if (!job) throw new Error('unknown stream');
      const out = job.push(msg.bytes);
      self.postMessage(
        { id, ok: true, type: 'chunk', data: out.data, corrections: out.corrections },
        [out.data.buffer],
      );
      return;
    }
    if (type === 'finish') {
      const job = streams.get(msg.streamId);
      if (!job) throw new Error('unknown stream');
      const out = job.finish();
      const summary = job.summary();
      streams.delete(msg.streamId);
      self.postMessage(
        { id, ok: true, type: 'done', data: out.data, corrections: out.corrections, summary },
        [out.data.buffer],
      );
      return;
    }
    if (type === 'abort') {
      streams.delete(msg.streamId);
      self.postMessage({ id, ok: true, type: 'aborted' });
      return;
    }
    const result = runJob(msg);
    self.postMessage({ id, ok: true, ...result }, [result.data.buffer]);
  } catch (err) {
    if (msg.streamId !== undefined) streams.delete(msg.streamId);
    self.postMessage({ id, ok: false, error: err.message });
  }
};
