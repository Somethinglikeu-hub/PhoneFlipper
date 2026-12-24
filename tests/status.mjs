import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import assert from 'node:assert/strict';

const page = readFileSync('frontend/index.html', 'utf8');
const code = page.slice(page.indexOf('let healthRequest'), page.indexOf('function updateStatus(online)'));
let calls = 0, online, ok = true;
const ctx = {
  AbortController, setTimeout, clearTimeout,
  document: { getElementById: () => ({ classList: { add() {}, remove() {} } }) },
  updateStatus(value) { online = value; },
  fetch: async () => {
    calls++;
    return { ok, json: async () => ({}) };
  }
};
runInNewContext(code, ctx);
await Promise.all([ctx.checkHealth(), ctx.checkHealth()]);
assert.equal(calls, 1);
assert.equal(online, true);
ok = false;
assert.equal(await ctx.checkHealth(), null);
assert.equal(calls, 2);
assert.equal(online, false);
