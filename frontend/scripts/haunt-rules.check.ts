// Run from frontend/: node --experimental-strip-types scripts/haunt-rules.check.ts
import assert from 'node:assert/strict';
import {flashAllowed, matchesSpell, rank, SCARE, scareAllowed, SPELLS} from '../src/lib/haunt-rules.ts';

assert.equal(flashAllowed(399, 0), false);
assert.equal(flashAllowed(400, 0), true);
assert.equal(flashAllowed(0, -Infinity), true);

// greedy stream: try to flash every 10 ms for a second and a bit
const shots: number[] = [];
let last = -Infinity;
for (let t = 0; t <= 1000; t += 10) {
  if (flashAllowed(t, last)) {
    shots.push(t);
    last = t;
  }
}
for (const s of shots) assert.ok(shots.filter((x) => x >= s && x < s + 1000).length <= 3, `too many flashes after ${s} ms`);

assert.equal(matchesSpell('Begone, restless phantoms', 'be gone restless phantoms'), true);
assert.equal(matchesSpell('Begone, restless phantoms', 'BEGONE! Restless... Phantoms?'), true);
assert.equal(matchesSpell('Begone, restless phantoms', 'restless phantoms'), false);
assert.equal(matchesSpell('Begone, restless phantoms', ''), false);
for (const s of SPELLS) assert.equal(matchesSpell(s, s), true, s);
assert.equal(rank(0), 'Apprentice Exorcist');
assert.equal(rank(5), 'Ghost Hunter');
assert.equal(rank(20), 'Grand Exorcist');

const s = (now: number, last = -Infinity, count = 0) => scareAllowed({now, loadedAt: 0, last, count});
assert.equal(s(44_000), false);
assert.equal(s(46_000), true);
assert.equal(s(46_000, -Infinity, 3), false);
assert.equal(s(1_000_000, 1_000_000 - 179_000, 1), false);
assert.equal(s(1_000_000, 1_000_000 - 180_000, 1), true);
assert.equal(SCARE.perSession, 3);

console.log('haunt-rules ok');
