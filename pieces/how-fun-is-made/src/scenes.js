// =====================================================================
//  HOW FUN IS MADE — the cast, the sets, the ten shots
// =====================================================================
const FUN = ['#f0648f', '#f6cf55', '#3f9f9a', '#8c7ad8', '#6cb8e6', '#7cc46a'];   // no orange: that is the spark's
const CU = TIMELINE.cues;
const at = (x, y, rot, sx, sy, fn) => { ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(sx, sy); fn(); ctx.restore(); };
const full = (c, key, p) => cut(rect(-40, -40, W + 80, H + 80, 0), c, { key, shadow: false, tear: 0, shade: false, pat: p });
// one big caption per shot, on torn paper, inside the phone-safe area
function say(str, t0, t1 = 99, o = {}) {
  if (TT < t0 - 1e-6 || TT >= t1) return;
  const f = () => tag(str, CX, o.y ?? 1425, o.size ?? 72, { rot: o.rot ?? -0.015, tape: false, fill: o.fill, color: o.color, s: t0 <= E0 + 0.01 ? 1 : popS(t0) });
  if (DEFER) DEFER.push(f); else f();
}

// ---- the ball. lvl 0 grey, 1 beach ball, 2 + sneakers, 3 + party hat. (x, y) is its middle; sq > 0 squashes it
function ball(x, y, r, o = {}) {
  const lvl = o.lvl ?? 0, sq = o.sq ?? 0, key = o.key ?? 'ball';
  at(x, y + r * sq * 0.9, o.tilt ?? 0, 1 + sq * 0.7, 1 - sq, () => {
    if (lvl >= 2) for (const s of [-1, 1]) {
      cut(capsulePts(s * r * 0.4, r * 0.8, s * r * 0.45, r * 1.14, r * 0.14), '#fff', { key: key + 'sock' + s, sb: 4 });
      cut(rect(s * r * 0.45 - r * 0.2 + s * r * 0.1, r * 1.08, r * 0.46, r * 0.25, r * 0.11), '#e2455f', { key: key + 'shoe' + s, sb: 6 });
    }
    cut(ellipsePts(0, 0, r, r, 0, 44), lvl ? FUN[0] : '#8f939c', {
      key, crayon: lvl ? null : '#6f737c',
      pat: lvl ? () => {
        const n = 8, a0 = o.spin ?? 0;
        for (let i = 0; i < n; i++) { ctx.fillStyle = i % 2 ? '#fffaf0' : FUN[(i / 2) % 4]; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, r * 1.2, a0 + i / n * TAU, a0 + (i + 1) / n * TAU); ctx.fill(); }
      } : null,
    });
    cut(ellipsePts(0, 0, r * 0.64, r * 0.6, 0, 34), lvl ? '#fff4d6' : '#b4b8bf', { key: key + 'f', sb: 4, sy: 2, tear: 0.6 });
    if (o.mood === 'sad') glum(0, -r * 0.06, r / 62); else face(0, -r * 0.06, r / 62, o.mood ?? 'smile');
    if (lvl >= 3 || o.hat != null) at(0, -r * 0.9 - (o.hat ?? 0), 0.12, 1, 1, () => {
      cut([[-r * 0.36, r * 0.1], [0, -r * 0.78], [r * 0.36, r * 0.1]], '#8c7ad8', { key: key + 'hat', pat: pat.stripes('#f6cf55', r * 0.1, r * 0.24, 0.5), sb: 6 });
      cut(ellipsePts(0, -r * 0.78, r * 0.13, r * 0.13, 0, 16), '#f0648f', { key: key + 'pom', sb: 4 });
    });
  });
}
// really sad, not cross: brows up in the middle, a wobbly mouth, a tear
function glum(x, y, s) {
  const I = PAL.ink;
  for (const d of [-1, 1]) {
    dot(x + d * 16 * s, y + 2 * s, 6.5 * s, I); dot(x + d * 16 * s + 2 * s, y - 1 * s, 2.2 * s, '#fff');
    ink([[x + d * 26 * s, y - 9 * s], [x + d * 10 * s, y - 16 * s]], { w: 3.2 * s, color: I, amt: 0.2, key: 'gl' + d });
  }
  ink(arcPts(x, y + 25 * s, 9 * s, Math.PI * 1.15, Math.PI * 1.85, 8), { w: 3.4 * s, color: I, amt: 0.3, key: 'glm' });
  const u = mod(TT, 1.5) / 1.5; cut(ellipsePts(x + 21 * s, y + (12 + u * 18) * s, 3.6 * s, 5.4 * s, 0, 12), '#8fd0f2', { key: 'tear', sb: 2, sy: 1, grain: false });
}
function cloudy(x, y, s, c, key) {
  for (const [dx, dy, r] of [[-80, 10, 55], [0, -24, 78], [84, 8, 58], [20, 22, 70]]) cut(ellipsePts(x + dx * s, y + dy * s, r * s * 1.15, r * s * 0.8, 0, 26), c, { key: key + dx, sb: 5, sy: 4 });
}
function gear(x, y, r, a, c, key) {
  const P = [], n = 10;
  for (let i = 0; i < n; i++) for (const [k, q] of [[0, 1], [0.28, 1], [0.36, 0.78], [0.92, 0.78]]) { const th = a + (i + k) / n * TAU; P.push([x + Math.cos(th) * r * q, y + Math.sin(th) * r * q]); }
  cut(P, c, { key, pat: pat.dots('rgba(255,255,255,0.22)', 4, 26) });
  cut(ellipsePts(x, y, r * 0.34, r * 0.34, 0, 24), PAL.paper, { key: key + 'h', sb: 4 });
  for (let i = 0; i < 3; i++) dot(x + Math.cos(a + i * TAU / 3) * r * 0.2, y + Math.sin(a + i * TAU / 3) * r * 0.2, r * 0.05);
}
function gauge(x, y, r, v, key) {   // v 0..1
  cut(ellipsePts(x, y, r, r, 0, 40), PAL.navy, { key: key + 'o' });
  cut(ellipsePts(x, y, r * 0.84, r * 0.84, 0, 40), PAL.paper, { key: key + 'i', shadow: false });
  for (let i = 0; i < 6; i++) { ctx.strokeStyle = FUN[[4, 2, 5, 1, 0, 3][i]]; ctx.lineWidth = r * 0.16; ctx.lineCap = 'butt'; ctx.beginPath(); ctx.arc(x, y, r * 0.66, Math.PI * (0.8 + i * 0.233), Math.PI * (0.8 + (i + 0.9) * 0.233)); ctx.stroke(); }
  const a = Math.PI * (0.85 + clamp(v, 0, 1.06) * 1.3) + Math.sin(TT * 40) * 0.02;
  ink([[x, y], [x + Math.cos(a) * r * 0.62, y + Math.sin(a) * r * 0.62]], { w: r * 0.07, color: '#d4382c', amt: 0.3, key: key + 'n' });
  dot(x, y, r * 0.09);
}
// ---- confetti: paper bits thrown from (x, y) at t0, then falling
function confetti(x, y, t0, n, key, pw = 1) {
  const t = TT - t0; if (t < 0) return;
  for (let i = 0; i < n; i++) {
    const R = RNG('conf', key, i), a = -Math.PI / 2 + R.n(1.15), v = R.r(700, 2100) * pw, k = (1 - Math.exp(-1.9 * t)) / 1.9;
    const px = x + Math.cos(a) * v * k + Math.sin(t * R.r(2, 5) + i) * 24, py = y + Math.sin(a) * v * k + 165 * t * t * R.r(0.5, 1);
    if (py > H + 30) continue;
    at(px, py, R.r(0, 6) + t * R.n(7), 1, 0.35 + 0.65 * Math.abs(Math.sin(t * R.r(4, 8) + i)), () => {
      ctx.fillStyle = FUN[i % 6]; const s = R.r(13, 24);
      if (i % 3) ctx.fillRect(-s, -s * 0.55, s * 2, s * 1.1); else { ctx.beginPath(); ctx.arc(0, 0, s * 0.8, 0, TAU); ctx.fill(); }
    });
  }
}

// =====================================================================
//  THE TOWN. on(i) says whether piece i has its colour yet: the factory always does.
// =====================================================================
function town(on, doors) {
  full(on(0) ? '#8fd3ee' : '#a4a9b0', 'sky' + on(0), on(0) ? pat.dots('rgba(255,255,255,0.28)', 5, 74) : pat.stripes('rgba(255,255,255,0.10)', 4, 34, 0.3));
  cut([[-50, 960], [180, 850], [430, 930], [700, 830], [1130, 930], [1130, 1400], [-50, 1400]], on(1) ? '#8ccf7a' : '#90959c', { key: 'hill' });
  // houses
  [[-30, 800, 230, '#f0648f', 2], [185, 890, 180, '#8c7ad8', 3], [905, 850, 230, '#f6cf55', 4]].forEach(([x, y, w, c, i]) => {
    cut(rect(x, y, w, 420, 2), on(i) ? c : '#83878f', { key: 'hs' + i, pat: pat.lines('rgba(255,255,255,0.14)', 28) });
    cut([[x - 22, y + 8], [x + w / 2, y - 120], [x + w + 22, y + 8]], on(i) ? '#3d4c8a' : '#676b73', { key: 'rf' + i });
    for (const [a, b] of [[0.18, 60], [0.58, 60], [0.18, 190], [0.58, 190]]) cut(rect(x + w * a, y + b, w * 0.24, 76, 2), on(i) ? '#fff2b8' : '#5b5f67', { key: 'wn' + i + a + b, sb: 3, sy: 2, grain: false });
  });
  // the factory: the only colour in a grey town
  for (const [x, i] of [[520, 0], [790, 1]]) {
    cut(rect(x, 470, 74, 270, 4), PAL.teal, { key: 'chim' + i, pat: pat.lines('rgba(255,255,255,0.35)', 46) });
    for (let k = 0; k < 3; k++) { const u = mod(TT * 0.45 + k / 3 + i * 0.17, 1); cut(ellipsePts(x + 37 + Math.sin(u * 5 + i) * 26, 450 - u * 190, 20 + u * 38, 18 + u * 32, 0, 18), FUN[(k + i * 3) % 6], { key: 'puff' + i + k, sb: 4, sy: 2, grain: false }); }
  }
  cut([[440, 735], [440, 640], [585, 735], [585, 640], [730, 735], [730, 640], [875, 735]], '#3d4c8a', { key: 'saw' });
  cut(rect(430, 725, 455, 480, 4), '#5cc0c9', { key: 'fac', pat: pat.stripes('rgba(255,255,255,0.16)', 26, 64) });
  cut(rect(452, 765, 411, 112, 8), '#fff4d6', { key: 'sign' });
  handText('FUN FACTORY', 657 - handW('FUN FACTORY', 55, 700) / 2, 842, 55, '#c2325a', { weight: 700, key: 'signt' });
  for (let i = 0; i < 9; i++) dot(474 + i * 46, 780, 7, (B >> 1) % 2 === i % 2 ? '#f6cf55' : '#f0648f');
  for (const x of [470, 785]) cut(rect(x, 930, 62, 90, 30), '#fff2b8', { key: 'fw' + x, sb: 4, sy: 2 });
  cut(rect(558, 925, 198, 282, 8), '#2b2f55', { key: 'door' });
  if (doors < 1) for (const s of [0, 1]) cut(rect(564 + s * 94 + (s ? 1 : -1) * doors * 92, 932, 92, 272, 4), '#f0648f', { key: 'dr' + s, sb: 4, pat: pat.lines('rgba(255,255,255,0.25)', 40) });
  cut([[-50, 1200], [400, 1186], [1130, 1204], [1130, 2000], [-50, 2000]], on(5) ? '#63b36a' : '#7b8087', { key: 'gr', sy: -4, pat: pat.stripes('rgba(255,255,255,0.10)', 5, 30, 0.3) });
  cut([[545, 1206], [770, 1206], [900, 2000], [140, 2000]], on(5) ? '#f3ddb0' : '#989da4', { key: 'path', shadow: false });
}

function sceneStreet() {
  town(() => false, TT > CU.hop ? ev(CU.hop, 0.3) * 0.95 : 0);
  cloudy(230, 420, 1.35, '#7d828b', 'cl1'); cloudy(840, 330, 0.9, '#888d96', 'cl2');
  const R = RNG('rain');
  ctx.strokeStyle = 'rgba(226,236,246,0.75)'; ctx.lineWidth = 5; ctx.lineCap = 'round'; ctx.beginPath();
  for (let i = 0; i < 46; i++) { const x = R.r(-20, 470), y = 500 + mod(R.r(0, 800) + TT * 1300, 800); ctx.moveTo(x, y); ctx.lineTo(x - 7, y + 40); }
  ctx.stroke();
  cut(ellipsePts(250, 1352, 190, 28, 0, 30), '#a9b4bf', { key: 'pud', shadow: false });
  // the ball sighs, looks up at the factory, hops to the door
  const hop = seg(TT, CU.hop, 3.0), hops = hop * 3, u = hops % 1, big = lerp(1, 0.62, hop);
  const sigh = hop ? 0 : 0.05 + 0.05 * Math.sin(TT * 3.2);
  ball(lerp(250, 655, hop), lerp(1225, 1130, hop) - (hop > 0 && hop < 1 ? Math.sin(u * Math.PI) * 130 : 0), 128 * big, { mood: TT < CU.look ? 'sad' : 'wow', sq: hop ? 0 : sigh, tilt: hop ? 0.12 : 0 });
  if (TT >= CU.look && TT < CU.hop) handText('?', 385, 1105 - 14 * ev(CU.look, 0.3), 130 * popS(CU.look), '#fff', { weight: 700, key: 'q' });
  say('Feeling a bit meh?', 0, CU.hop);
  say("Let's fix that!", CU.hop);
}

// =====================================================================
//  INSIDE THE FACTORY
// =====================================================================
function hall(wall, key, belt = true) {
  full(wall, 'wall' + key, pat.stripes('rgba(255,255,255,0.13)', 46, 120));
  gear(930, 420, 130, TT * 1.6, '#6c5bb5', 'g1' + key); gear(1065, 590, 92, -TT * 2.2 + 0.3, '#f0648f', 'g2' + key);
  cut(rect(-40, 560, 190, 54, 8), '#3d4c8a', { key: 'pipe' + key }); cut(rect(96, 560, 54, 660, 8), '#3d4c8a', { key: 'pipe2' + key, pat: pat.lines('rgba(255,255,255,0.22)', 90) });
  cut(rect(-40, 1180, W + 80, 900, 0), '#39406e', { key: 'fl' + key, tear: 0, sy: -5, pat: pat.gingham('rgba(255,255,255,0.06)', 60) });
  if (!belt) return;
  cut(rect(-40, 1150, W + 80, 92, 10), '#23284d', { key: 'belt' });
  ctx.save(); ctx.beginPath(); ctx.rect(-40, 1156, W + 80, 78); ctx.clip(); ctx.fillStyle = '#f6cf55';
  for (let x = -120 + mod(TT * 300, 120); x < W + 120; x += 120) { ctx.beginPath(); ctx.moveTo(x, 1156); ctx.lineTo(x + 34, 1156); ctx.lineTo(x + 4, 1234); ctx.lineTo(x - 30, 1234); ctx.fill(); }
  ctx.restore();
  for (let i = 0; i < 6; i++) { const x = 70 + i * 190; cut(ellipsePts(x, 1268, 34, 34, 0, 20), '#cfd4e6', { key: 'rol' + i, sb: 4 }); const a = TT * 6; ink([[x - Math.cos(a) * 22, 1268 - Math.sin(a) * 22], [x + Math.cos(a) * 22, 1268 + Math.sin(a) * 22]], { w: 6, color: '#39406e', amt: 0.2, key: 'rk' + i }); }
}
const stepTag = (n) => { const f = () => tag(String(n), 170, 350, 130, { rot: -0.08, fill: '#fff4d6' }); if (DEFER) DEFER.push(f); else f(); };

function sceneColour() {
  hall('#58b3ad', 'c');
  const hit = TT >= CU.paint, k = TT - CU.paint;
  // three paint buckets tip over
  [0, 1, 3].forEach((c, i) => {
    const x = 290 + i * 190, tip = EZ.back(seg(TT, CU.paint - 0.4 + i * 0.06, CU.paint - 0.1 + i * 0.06)) * 1.9;
    ink([[x, -20], [x, 470]], { w: 9, color: '#26315f', key: 'rope' + i, amt: 0.6 });
    at(x, 480, tip * (i === 2 ? -1 : 1), 1, 1, () => {
      cut([[-74, 0], [74, 0], [56, 140], [-56, 140]], '#eef0f6', { key: 'bk' + i, pat: pat.lines('rgba(60,70,120,0.2)', 46) });
      cut(ellipsePts(0, 2, 74, 20, 0, 26), FUN[c], { key: 'bkp' + i, sb: 3, sy: 1 });
    });
    const fall = seg(TT, CU.paint - 0.2, CU.paint + 0.02), end = seg(TT, CU.paint + 0.35, CU.paint + 0.7);
    if (fall > 0 && end < 1) { const y0 = lerp(560, 1000, end), y1 = lerp(570, 1010, fall); if (y1 > y0) cut(capsulePts(x + (480 - x) * 0.25, y0, 480 + (i - 1) * 80, y1, 64), FUN[c], { key: 'pour' + i, sb: 5 }); }
  });
  // splats on the wall, drawn from the hit on
  if (hit) for (let i = 0; i < 15; i++) {
    const R = RNG('spl', i), a = i / 15 * TAU + R.n(0.2), d = R.r(230, 430) * EZ.o3(seg(k, 0, 0.3)), s = R.r(16, 46);
    cut(ellipsePts(480 + Math.cos(a) * d, 985 + Math.sin(a) * d * 0.8, s, s * 0.85, a, 18), FUN[[0, 1, 3][i % 3]], { key: 'sp' + i, sb: 3, sy: 2, grain: false });
  }
  const inn = EZ.o3(seg(TT, 2.85, 3.6));
  ball(lerp(-80, 480, inn), 1005, 148, { lvl: hit ? 1 : 0, mood: !hit ? (TT > 3.6 ? 'wow' : 'sad') : k < 0.5 ? 'wow' : 'happy', sq: hit ? 0.32 * Math.exp(-k * 7) * Math.cos(k * 20) : 0, spin: hit ? k * 1.3 : 0, tilt: hit ? Math.sin(k * 7) * 0.1 : 0 });
  spark(825, 1050, 84, { mood: hit ? 'happy' : 'focus', key: 'boss', rays: 9 });
  stepTag(1); say('Add some colour', 3);
}

const BOUNCE_T = 1.25;   // one bounce; it meets the bell at its top
function sceneBounce() {
  hall('#f2c84b', 'b', false);
  const t = TT - 5.5;
  // launch at 6.125, top at 6.75, down at 7.375, up again
  const tl = t - 0.625, pu = tl < 0 ? 0 : mod(tl, BOUNCE_T) / BOUNCE_T, air = tl < 0 ? 0 : 4 * pu * (1 - pu);
  const drop = tl < 0 ? EZ.i2(seg(t, 0, 0.4)) : 1, press = tl < 0 ? Math.sin(seg(t, 0.4, 0.625) * Math.PI) : Math.max(0, 1 - air * 7) * 0.8;
  const top = 1040 + press * 110, y = tl < 0 ? lerp(700, top, drop) - 150 + 20 : lerp(top - 130, 560, air);
  // the bell
  const ding = TT - CU.ding, sw = ding > 0 ? Math.sin(ding * 22) * 0.3 * Math.exp(-ding * 2.4) : 0;
  ink([[480, -20], [480, 250]], { w: 10, color: '#26315f', key: 'br', amt: 0.5 });
  at(480, 250, sw, 1, 1, () => { cut(ellipsePts(0, 128, 24, 24, 0, 16), '#26315f', { key: 'clap' }); cut([[-30, 0], [30, 0], [64, 80], [100, 120], [-100, 120], [-64, 80]], '#e2455f', { key: 'bell', pat: pat.lines('rgba(255,255,255,0.25)', 34) }); });
  if (ding > 0 && ding < 0.6) burst(480, 330, 130 + ding * 160, 200 + ding * 260, { key: 'dg', n: 14, c: '#fff', w: 10 });
  // the spring
  cut(rect(300, 1270, 360, 60, 10), '#e2455f', { key: 'base' });
  const Z = []; for (let i = 0; i <= 8; i++) Z.push([480 + (i % 2 ? 120 : -120), lerp(1268, top + 34, i / 8)]);
  ink(Z, { w: 26, color: '#26315f', key: 'spr', amt: 1 }); ink(Z, { w: 14, color: '#cfd4e6', key: 'spr', amt: 1 });
  cut(rect(320, top, 320, 46, 18), '#6c5bb5', { key: 'plate' });
  if (air > 0.25) for (const x of [370, 480, 590]) ink([[x, y + 230], [x, y + 230 + air * 130]], { w: 9, color: '#fff', key: 'sw' + x, amt: 1 });
  ball(480, y, 140, { lvl: tl > 0 ? 2 : 1, mood: tl < 0 ? 'wow' : air > 0.35 ? 'happy' : 'smile', sq: press * 0.3 - (air > 0.05 && air < 0.8 ? 0.08 : 0), spin: tl > 0 ? tl * 2.4 : 0, tilt: Math.sin(t * 5) * 0.08 });
  // the spark pulls along, hopping when the ball does
  spark(835, 1140 - air * 90, 84, { mood: air > 0.5 ? 'happy' : 'smile', key: 'boss', rays: 9 });
  stepTag(2); say('Add some bounce', 5.5);
}

function feather(x, y, a, c, key) {
  at(x, y, a, 1, 1, () => {
    ink([[0, 0], [330, 0]], { w: 12, color: '#fff4d6', key: key + 'q', amt: 1 });
    for (let i = 0; i < 9; i++) for (const s of [-1, 1]) cut(rot(ellipsePts(110 + i * 25, s * 26, 46 - Math.abs(i - 3) * 2, 15, 0, 14), 110 + i * 25, s * 26, s * -0.75 + Math.PI), c, { key: key + i + s, sb: 3, sy: 2, grain: false });
  });
}
function sceneGiggles() {
  hall('#f08fb0', 'g');
  const t = TT - 8, wig = Math.sin(TT * 17), hat = TT >= CU.hat - 0.4;
  // "ha" notes fly out, one every 8th
  for (let i = 0; i < 9; i++) {
    const t0 = 8.25 + i * 0.25; if (TT < t0) continue;
    const a = TT - t0, side = i % 2 ? 1 : -1, x = 480 + side * (215 + (i % 3) * 50), y = 790 - (i % 4) * 85 - a * 80;
    if (a < 1.1) tag(i % 3 === 2 ? 'hee!' : 'ha!', x, y, 74, { s: popS(t0), rot: side * 0.14, tape: false, fill: ['#fff4d6', '#f6cf55', '#bfe8f7'][i % 3] });
  }
  if (TT > CU.hat) burst(480, 820, 250 + (TT - CU.hat) * 120, 330 + (TT - CU.hat) * 200, { key: 'ht', n: 12, c: '#fff', w: 9 });
  ball(480 + wig * 9, 985 + Math.abs(Math.sin(TT * 14)) * -22, 162, { lvl: 2, mood: 'happy', tilt: wig * 0.12, sq: 0.06 + 0.06 * Math.sin(TT * 28), hat: hat ? 620 * (1 - EZ.i2(seg(TT, CU.hat - 0.4, CU.hat))) + Math.abs(Math.sin((TT - CU.hat) * 9)) * 30 * Math.exp(-Math.max(0, TT - CU.hat) * 6) : null });
  feather(10 + wig * 26, 1080, -0.1 + wig * 0.07, '#8c7ad8', 'f1');
  at(960 - wig * 26, 1010, 0, -1, 1, () => feather(0, 0, 0.04 - wig * 0.07, '#f6cf55', 'f2'));
  spark(872, 1030 + wig * 10, 84, { mood: 'happy', key: 'boss', rays: 9 });
  stepTag(3); say('Add lots of giggles', 8);
}

// ---- the rush: four shots, each finished on its first frame
function sceneGears() {
  full('#6c5bb5', 'rg', pat.dots('rgba(255,255,255,0.14)', 9, 80));
  gear(400, 780, 390, TT * 5, '#f6cf55', 'G1'); gear(860, 1290, 290, -TT * 6.7 + 0.2, '#f0648f', 'G2'); gear(160, 1400, 240, -TT * 8 + 0.1, '#5cc0c9', 'G3');
}
function sceneGauge() {
  full('#f2c84b', 'rga', pat.stripes('rgba(255,255,255,0.2)', 50, 110, 0.6));
  gauge(480, 900, 410, 0.8 + (TT - 10.75) * 1.2, 'GG');
  tag('FUN', 480, 1130, 130, { rot: 0, tape: false, fill: '#fff4d6' });
}
function sceneFace() {
  full('#58b3ad', 'rf', pat.stripes('rgba(255,255,255,0.16)', 60, 130));
  ball(480, 960, 470, { lvl: 3, mood: 'wow', spin: TT * 1.5, tilt: Math.sin(TT * 60) * 0.02 });
}
function sceneBoss() {
  full('#8c7ad8', 'rb', pat.dots('rgba(255,255,255,0.18)', 12, 90));
  spark(480, 930, 480, { mood: 'wow', key: 'boss', rays: 9 });
}

function sceneButton() {
  full('#141c40', 'dark', pat.dots('rgba(255,255,255,0.05)', 6, 90));
  // a single lamp
  ctx.fillStyle = 'rgba(255,236,170,0.13)'; ctx.beginPath(); ctx.moveTo(430, 330); ctx.lineTo(530, 330); ctx.lineTo(900, 1290); ctx.lineTo(60, 1290); ctx.fill();
  ink([[480, -20], [480, 280]], { w: 8, color: '#0c1230', key: 'lw', amt: 0.4 });
  cut([[400, 330], [440, 262], [520, 262], [560, 330]], '#3d4c8a', { key: 'lamp' }); cut(ellipsePts(480, 334, 44, 16, 0, 18), '#fff2b8', { key: 'bulb', shadow: false });
  cut(rect(-40, 1250, W + 80, 800, 0), '#0f1533', { key: 'df', tear: 0, sy: -4 });
  const down = seg(TT, CU.press, CU.press + 0.1);
  cut(ellipsePts(480, 1190, 250, 70, 0, 40), '#f6cf55', { key: 'bb', pat: pat.stripes('#23284d', 26, 60, 0.7) });
  cut(rect(330, 1030 + down * 70, 300, 150 - down * 70, 46), '#a8202f', { key: 'bt0' });
  cut(ellipsePts(480, 1035 + down * 72, 152, 52, 0, 36), '#ee3d4c', { key: 'bt1', sb: 4 });
  // the ball and the spark look at it, then the spark jumps
  ball(185, 1145, 92, { lvl: 3, mood: 'wow', key: 'b8' });
  const j = seg(TT, CU.press - 0.4, CU.press), x = lerp(800, 480, j), y = lerp(1160, 955, j) - Math.sin(j * Math.PI) * 260 + down * 62;
  spark(x, y, 96, { mood: j > 0 ? 'happy' : 'smile', key: 'boss', rays: 9 });
  say('Now press the button…', 11.5, 99, { size: 66 });
}

function scenePayoff() {
  const t = TT - 13, on = (i) => [0, 0.125, 0.25, 0.375, 0.5, 0][i] <= t + 1e-6;
  town(on, 1);
  // a sun with a face
  const sk = popS(13.25);
  if (sk > 0) at(190, 420, 0, sk, sk, () => { for (let i = 0; i < 12; i++) { const a = i / 12 * TAU + TT * 0.5; cut(capsulePts(Math.cos(a) * 110, Math.sin(a) * 110, Math.cos(a) * 158, Math.sin(a) * 158, 22), '#f6cf55', { key: 'ray' + i, sb: 3, sy: 2, grain: false }); } cut(ellipsePts(0, 0, 98, 98, 0, 34), '#f9dc72', { key: 'sun' }); face(0, 0, 1.45, 'happy'); });
  // friends pop out of the door and bounce everywhere
  [[600, 1270, 70, 13.5], [870, 1250, 76, 13.75], [80, 1290, 50, 14], [735, 1320, 58, 14.25], [960, 1120, 46, 14.5], [500, 1330, 44, 14.75]].forEach(([x, y, r, t0], i) => {
    if (TT < t0) return; const u = EZ.o3(seg(TT, t0, t0 + 0.45)), b = Math.abs(Math.sin((TT - t0) * TAU + i * 0.0));
    ball(lerp(657, x, u), lerp(1080, y, u) - b * (90 + i * 12), r, { lvl: i % 2 ? 3 : 2, mood: 'happy', key: 'fr' + i, spin: TT * 2 + i, sq: b < 0.15 ? 0.14 : 0 });
  });
  // the star of the show flies out at you, and bounces on the beat
  const u = EZ.o3(seg(t, 0, 0.5)), b = Math.abs(Math.sin(t * TAU / 2 * 2));
  ball(lerp(657, 290, u), lerp(1060, 1110, u) - Math.sin(u * Math.PI) * 120 - (t > 0.5 ? b * 130 : 0), lerp(60, 182, u), { lvl: 3, mood: 'happy', spin: TT * 1.6, tilt: Math.sin(TT * 6) * 0.1, sq: t > 0.5 && b < 0.2 ? 0.12 : 0 });
  const sj = Math.abs(Math.sin(t * TAU / 2 * 2 + 0.8));
  spark(790, 640 - sj * 60, 88, { mood: 'happy', key: 'boss', rays: 9 });
  confetti(657, 1040, 13, 150, 'a'); confetti(250, 1500, 14, 60, 'b', 1.05); confetti(800, 1500, 15, 60, 'c', 1.05); confetti(480, 1500, 16, 60, 'd', 1.05);
  say('Fun, freshly made!', 13, CU.handle, { size: 78, fill: '#f6cf55' });
  say('@the.funfactory26', CU.handle, 99, { size: 78, fill: '#f6cf55' });
}
