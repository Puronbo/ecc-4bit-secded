import { runJob } from './codec-jobs.js';

self.onmessage = (event) => {
  const { id, mode, action, bytes } = event.data;
  try {
    const result = runJob({ mode, action, bytes });
    self.postMessage({ id, ok: true, ...result }, [result.data.buffer]);
  } catch (err) {
    self.postMessage({ id, ok: false, error: err.message });
  }
};
