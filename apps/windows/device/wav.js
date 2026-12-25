// SPDX-License-Identifier: GPL-3.0-or-later
// An AudioBuffer as the bytes of a 16-bit WAV file. If it's louder than a file can hold, the whole thing comes down to fit.
export function wavOf(buffer) {
  const n = buffer.length, ch = Math.min(2, buffer.numberOfChannels), data = Array.from({ length: ch }, (_, c) => buffer.getChannelData(c));
  let peak = 1; for (const d of data) for (let i = 0; i < n; i++) { const v = Math.abs(d[i]); if (v > peak) peak = v; }
  const out = new Uint8Array(44 + n * ch * 2), v = new DataView(out.buffer), text = (at, s) => { for (let i = 0; i < s.length; i++) out[at + i] = s.charCodeAt(i); };
  text(0, 'RIFF'); v.setUint32(4, 36 + n * ch * 2, true); text(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, ch, true);
  v.setUint32(24, buffer.sampleRate, true); v.setUint32(28, buffer.sampleRate * ch * 2, true); v.setUint16(32, ch * 2, true); v.setUint16(34, 16, true); text(36, 'data'); v.setUint32(40, n * ch * 2, true);
  for (let i = 0, at = 44; i < n; i++) for (let c = 0; c < ch; c++, at += 2) v.setInt16(at, Math.max(-32768, Math.min(32767, Math.round(data[c][i] / peak * 32767))), true);
  return out;
}
