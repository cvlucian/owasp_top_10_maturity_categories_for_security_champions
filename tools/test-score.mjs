// Test the delivered calculator itself, with no runtime or package imports from the HTML.
import { strict as assert } from 'node:assert';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const page = readFileSync(new URL('../downloads/Security_Champions_2.0.html', import.meta.url), 'utf8');
const start = page.indexOf('const belts=');
const end = page.indexOf('const examples=', start);
assert.ok(start > 0 && end > start, 'Cannot find the planner scoring function');
const score = vm.runInNewContext(page.slice(start, end) + '\nevaluate', {}, { timeout: 1000 });

for (const invalid of [[], Array(10).fill(-1), Array(10).fill(4), Array(10).fill(1.5)]) {
  assert.throws(() => score(invalid));
}
const profile = Array(10).fill(0);
const count = Object.create(null);
const combinations = 4 ** profile.length;
for (let code = 0; code < combinations; code++) {
  let steps = 0, intermediate = 0, advanced = 0;
  for (let i = 0; i < profile.length; i++) {
    const level = (code >> (i * 2)) & 3;
    profile[i] = level;
    // Independent implementation of the original worksheet's inclusive steps.
    if (level >= 1) steps++;
    if (level >= 2) { steps++; intermediate++; }
    if (level === 3) { steps++; advanced++; }
  }
  let expected = 'No belt';
  if (steps >= 5) expected = 'White';
  if (steps >= 10 && intermediate >= 2 && advanced >= 1) expected = 'Green';
  if (steps >= 15 && advanced >= 3) expected = 'Black';
  const actual = score(profile);
  if (actual.total !== steps || actual.m2 !== intermediate ||
      actual.m3 !== advanced || actual.belt !== expected) {
    throw new Error(JSON.stringify({profile, actual, expected, steps, intermediate, advanced}));
  }
  count[actual.belt] = (count[actual.belt] || 0) + 1;
}
console.log('Verified all %d maturity profiles.', combinations, count);
