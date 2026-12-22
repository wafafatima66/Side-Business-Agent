// Cameras. Every shot change is a hard cut on the beat.
const ERA_BG = ['#a4a9b0', '#58b3ad', '#f2c84b', '#f08fb0', '#6c5bb5', '#f2c84b', '#58b3ad', '#8c7ad8', '#141c40', '#8fd3ee'];
function pieceCam(era, t) {
  if (era === 0) return push(t, 0.2, 2.0, { z: 1.12, p: [300, 1150], to: [330, 1080] }, 2.0, 2.6);
  if (era === 3) return push(t, 8.3, 9.6, { z: 1.14, p: [480, 960], to: [480, 930] });
  if (era === 8) return push(t, 11.5, 12.9, { z: 1.18, p: [480, 1010], to: [480, 960] });
  if (era === 9) { const k = Math.max(0, 1 - (t - 13) / 0.5); return k > 0 ? camOf({ z: 1 + 0.05 * k, p: [480, 960], to: [480 + Math.sin(t * 90) * 16 * k, 960 + Math.cos(t * 77) * 16 * k] }) : null; }
  return null;
}
const BRIDGES = [];
