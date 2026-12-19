import music from '../sound/music.ogg';

let ac, out, eng, low, vol, muted = false;
const tone = (f, t, d, type = 'triangle', g = .2, to = f) => {
  const o = ac.createOscillator(), a = ac.createGain(), s = ac.currentTime + t;
  o.type = type; o.frequency.setValueAtTime(f, s); o.frequency.exponentialRampToValueAtTime(to, s + d);
  a.gain.setValueAtTime(0, s); a.gain.linearRampToValueAtTime(g, s + .015); a.gain.exponentialRampToValueAtTime(.001, s + d);
  o.connect(a).connect(out); o.start(s); o.stop(s + d + .05);
};
const noise = (d, f, g) => {
  const b = ac.createBuffer(1, ac.sampleRate * d, ac.sampleRate), c = b.getChannelData(0);
  for (let i = 0; i < c.length; i++) c[i] = (Math.random() * 2 - 1) * (1 - i / c.length) ** 2;
  const s = ac.createBufferSource(), q = ac.createBiquadFilter(), a = ac.createGain();
  s.buffer = b; q.type = 'lowpass'; q.frequency.value = f; a.gain.value = g; s.connect(q).connect(a).connect(out); s.start();
};
const FX = {
  pick: (n) => [0, 4, 7, 12].forEach((k, i) => tone(440 * 2 ** ((k + n) / 12), i * .07, .35)),
  horn: () => { tone(330, 0, .5, 'sawtooth', .13); tone(415, 0, .5, 'sawtooth', .11); },
  growl: () => { tone(95, 0, .9, 'sawtooth', .28, 52); tone(101, 0, .9, 'square', .1, 47); noise(.8, 420, .4); },
  hit: () => { noise(.4, 900, .9); tone(130, 0, .35, 'square', .22, 38); },
  bump: () => noise(.18, 500, .5),
  win: () => [0, 4, 7, 12, 7, 12, 16, 19].forEach((k, i) => tone(392 * 2 ** (k / 12), i * .13, .55, 'triangle', .22)),
  lose: () => [7, 4, 2, -5].forEach((k, i) => tone(262 * 2 ** (k / 12), i * .24, .6, 'triangle', .22)),
};
export const sound = {
  start() {
    if (ac) { ac.resume(); return; }
    ac = new AudioContext(); out = ac.createGain(); out.gain.value = muted ? 0 : .8; out.connect(ac.destination);
    eng = [ac.createOscillator(), ac.createOscillator()]; low = ac.createBiquadFilter(); vol = ac.createGain();
    low.type = 'lowpass'; vol.gain.value = 0;
    eng.forEach((o, i) => { o.type = i ? 'square' : 'sawtooth'; o.connect(low); o.start(); });
    low.connect(vol).connect(out);
    ac.decodeAudioData(music.buffer.slice(music.byteOffset, music.byteOffset + music.byteLength)).then((b) => {
      const s = ac.createBufferSource(), g = ac.createGain();
      g.gain.value = .32; s.buffer = b; s.loop = true; s.connect(g).connect(out); s.start();
    }).catch((e) => console.warn('Музыка не загрузилась', e));
  },
  play(n, x) { if (ac) FX[n](x); },
  engine(on, v, gas) {
    if (!ac) return;
    const t = ac.currentTime, f = 34 + (v % 6.5) * 6 + v * 2.2;
    eng[0].frequency.setTargetAtTime(f, t, .06); eng[1].frequency.setTargetAtTime(f / 2, t, .06);
    low.frequency.setTargetAtTime(170 + v * 24 + (gas ? 140 : 0), t, .1); vol.gain.setTargetAtTime(on ? (gas ? .15 : .09) : 0, t, .12);
  },
  mute() { muted = !muted; if (out) out.gain.value = muted ? 0 : .8; },
};
