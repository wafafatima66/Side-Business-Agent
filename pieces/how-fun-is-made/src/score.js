  // SCORE BODY — grey and slow, a groove that gains a part per station, four hits, silence, the loudest chord
  const cu = TIMELINE.cues;
  const line = (t0, notes, vel, bright, step = E8) => notes.forEach((n, i) => { if (n) pluck(t0 + i * step, nz(n), vel, (i % 2 ? 0.2 : -0.2), 0.28, bright, 0.22); });
  const kick = (t, v = 0.28) => { blip(t, 150, 48, 0.12, v); }, hat = (t, v = 0.10) => noiseHit(t, 0.04, 'highpass', 7000, 0.8, v, 0.2), clap = (t, v = 0.16) => noiseHit(t, 0.09, 'bandpass', 1700, 1.2, v, -0.1, 0.2);
  // 1 grey: rain and a tired little tune
  to = 'm';
  pad(0.0, 3.0, ['D3', 'F3', 'A3'], 0.010, { type: 'triangle', cut: 620, att: 0.05, rel: 0.2 });
  [['A4', 0.25], ['F4', 0.75], ['D4', 1.0]].forEach(([n, t]) => pluck(t, nz(n), 0.10, 0, 0.6, 1300, 0.35));
  [['D4', 2.0], ['Fs4', 2.25], ['A4', 2.5], ['D5', 2.75]].forEach(([n, t]) => pluck(t, nz(n), 0.14, 0.1, 0.35, 3000, 0.3));
  to = 's';
  for (let i = 0; i < 40; i++) noiseHit(i * 0.072, 0.05, 'bandpass', 2600 + (i * 733) % 1800, 2, 0.035, (i % 5 - 2) * 0.3);
  blip(cu.look, 420, 860, 0.16, 0.09);
  for (let i = 0; i < 3; i++) blip(cu.hop + i / 3, 260, 520, 0.14, 0.10, -0.3 + i * 0.3);
  // 2 the stations
  to = 'm';
  const A = ['D4', null, 'A4', 'Fs4', 'D4', 'A4', 'B4', 'A4', 'Fs4', 'D4'], G = ['G4', null, 'B4', 'D5', 'G4', 'B4', 'D5', 'E5', 'D5', 'B4'], E = ['A4', 'Cs5', 'E5', 'A5', 'E5', 'Cs5', 'A4', 'E5', 'A5', 'B5'];
  line(3.0, A, 0.13, 3000); line(5.5, G, 0.14, 3400); line(8.0, E, 0.15, 4200);
  for (let t = 3.0; t < 10.5 - 1e-6; t += BEAT) kick(t, 0.24);
  [['D2', 3.0], ['G3', 5.5], ['A2', 8.0]].forEach(([n, t0]) => { if (t0 > 3) for (let i = 0; i < 10; i++) if (i % 2 || i % 4 === 0) bass(t0 + i * E8, nz(n) / (n === 'G3' ? 2 : 1), 0.22); });
  for (let t = 5.75; t < 10.5 - 1e-6; t += BEAT) hat(t);
  for (let t = 8.25; t < 10.5 - 1e-6; t += BEAT) clap(t, 0.12);
  pad(8.0, 10.55, ['A3', 'Cs4', 'E4'], 0.018, { cut: 1400, att: 0.1, rel: 0.1 });
  to = 's';
  sweep(3.75, 4.0, 0.02, 500, 2400); noiseHit(cu.paint, 0.22, 'lowpass', 1500, 0.8, 0.34, 0, 0.2, 260); blip(cu.paint, 300, 90, 0.2, 0.2);
  for (let i = 0; i < 5; i++) blip(cu.paint + 0.1 + i * 0.06, 700 + i * 130, 400, 0.05, 0.05, i * 0.2 - 0.4);
  for (const t of [6.125, 7.375]) { blip(t, 140, 720, 0.3, 0.2); blip(t + 0.06, 180, 900, 0.26, 0.08); }
  chime(cu.ding, [nz('D6'), nz('Fs6')], 0.12);
  for (let i = 0; i < 9; i++) { const t = 8.25 + i * E8; blip(t, 640 + (i % 3) * 120, 900 + (i % 3) * 140, 0.06, 0.07, i % 2 ? 0.4 : -0.4); blip(t + 0.1, 600 + (i % 3) * 120, 820, 0.06, 0.05, i % 2 ? 0.4 : -0.4); }
  blip(cu.hat, 900, 300, 0.1, 0.12); noiseHit(cu.hat, 0.06, 'lowpass', 900, 0.8, 0.2);
  // 3 the rush: a hit per cut, everything over before the lights go out
  to = 'm';
  ['A4', 'B4', 'Cs5', 'E5'].forEach((n, i) => { const t = 10.5 + i * E8; pluck(t, nz(n), 0.22, 0, 0.18, 4600, 0.05); pluck(t + E16, nz(n) * 2, 0.10, 0.2, 0.1, 4600, 0); kick(t, 0.3); noiseHit(t, 0.07, 'bandpass', 1600 + i * 500, 1.4, 0.3); });
  riser(10.5, 11.45, 0.03);
  // 4 the button: a lamp hum, one jump, one click
  to = 's';
  drone(11.7, 12.85, 98, 0.0022, { att: 0.2, rel: 0.1 });
  blip(cu.press - 0.4, 280, 520, 0.18, 0.012); noiseHit(cu.press, 0.02, 'highpass', 2400, 1, 0.03);
  // 5 the doors burst: the loudest moment, then a dance
  to = 'm';
  for (const n of ['D4', 'Fs4', 'A4', 'D5']) pluck(13, nz(n), 0.5, 0, 0.4, 5200, 0.2);
  chime(13.0, [nz('D6'), nz('Fs6'), nz('A6')], 0.18); sub(13.0, 0.9); noiseHit(13.0, 0.45, 'lowpass', 5200, 0.6, 0.7, 0, 0.3, 500);
  pad(13.05, 17.52, ['D3', 'A3', 'D4', 'Fs4'], 0.026, { cut: 1300, att: 0.25, rel: 0.4, send: 0.4 });
  line(13.5, ['A4', 'D5', 'Fs5', 'D5', 'B4', 'D5', 'G4', 'B4', 'A4', 'Cs5', 'E5', 'Cs5', 'D5', null, 'D5'], 0.11, 3800);
  for (let t = 13.5; t < 17.0 + 1e-6; t += BEAT) { kick(t, 0.18); bass(t, nz(t < 14.5 ? 'D3' : t < 15.5 ? 'G3' : t < 16.5 ? 'A2' : 'D3') / (t >= 14.5 && t < 15.5 ? 2 : 1), 0.18); }
  for (let t = 13.75; t < 16.9; t += BEAT) { hat(t, 0.07); clap(t, 0.07); }
  to = 's';
  for (let i = 0; i < 6; i++) blip(13.5 + i * E8, 380 + i * 60, 820 + i * 60, 0.09, 0.07, i % 2 ? 0.4 : -0.4);
  for (const t of [14, 15, 16]) noiseHit(t, 0.16, 'lowpass', 2600, 0.7, 0.16, t === 14 ? -0.4 : t === 15 ? 0.4 : 0, 0.2, 500);
