import { encode, decode } from './ecc.js';

const $ = (id) => document.getElementById(id);
function toBytes(s) { return new TextEncoder().encode(s); }
function fromBytes(b) { return new TextDecoder().decode(b); }
function toHex(b) { return Array.from(b).map(x => x.toString(16).padStart(2, '0')).join(' '); }
function fromHex(s) { const parts=s.trim().split(/[\s,]+/).filter(Boolean); const out=new Uint8Array(parts.length); for(let i=0;i<parts.length;i++) out[i]=parseInt(parts[i],16); return out; }

(async () => {
  const { pending } = await chrome.storage.session.get('pending');
  if (!pending) { $('status').textContent='No pending action.'; return; }
  const { text, action } = pending;
  $('in').value = text;
  try {
    if (action === 'encode') {
      const enc = encode(toBytes(text));
      $('out').value = toHex(enc);
      $('status').textContent = 'Encoded.';
      $('status').className='ok';
    } else {
      const dec = decode(fromHex(text));
      $('out').value = fromBytes(dec);
      $('status').textContent = 'Decoded.';
      $('status').className='ok';
    }
  } catch (e) {
    $('status').textContent = e.message; $('status').className='err';
  }
})();