import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';
import { Counter, Trend, Gauge } from 'k6/metrics';

const profile = JSON.parse(open(__ENV.PROFILE));
const catalog = JSON.parse(open('../application/fixtures/catalog.json'));
const ip = __ENV.GUEST_IP || '';
const allowed = (__ENV.ALLOWED_IPS || '').split(',');
const octets = ip.split('.').map(Number);
const privateIP = octets.length === 4 && octets.every(x => Number.isInteger(x) && x >= 0 && x <= 255)
  && (octets[0] === 10 || (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31)
      || (octets[0] === 192 && octets[1] === 168));
const syntheticLoopback = __ENV.SYNTHETIC_LOOPBACK === '1' && profile.phase === 'smoke' && ip === '127.0.0.1';
if ((!privateIP && !syntheticLoopback) || !allowed.includes(ip) || octets.join('.') !== ip) throw new Error('Unapproved guest IPv4');
if (!/^[A-Za-z0-9_-]{1,64}$/.test(__ENV.RUN_ID || '')) throw new Error('Invalid run ID');
if (!['smoke','pilot','formal','demo'].includes(profile.phase) || profile.phase !== __ENV.MODE)
  throw new Error('Wrong profile phase');
if (profile.phase === 'formal' && (!profile.frozen || profile.duration_s !== 300)) throw new Error('Unfrozen formal profile');
if (profile.phase === 'formal') {
  const durations = [30,60,10,60,60,60,20];
  const factors = [.05,.25,1.5,1.5,.25,.05,.05];
  if (!profile.freeze || !profile.freeze.hardware || !profile.freeze.software || !profile.freeze.protocol
      || !profile.freeze.pilot_evidence || profile.freeze.pilot_evidence.length < 4
      || !/^[a-f0-9]{40}$/.test(profile.freeze.commit || '') || profile.stages.length !== 7
      || !Number.isInteger(profile.capacity) || profile.capacity < 1
      || profile.stages.some((s,i) => s.duration_s !== durations[i]
        || s.target !== Math.min(profile.safety.max_rate,Math.max(1,Math.floor(profile.capacity*factors[i]+.5))))
      || profile.start_rate !== profile.stages[0].target) throw new Error('Invalid formal freeze or shape');
}
if (profile.vus < 1 || profile.vus > profile.safety.max_vus || profile.start_rate < 1
    || profile.start_rate > profile.safety.max_rate || profile.request_timeout_s !== 2
    || profile.graceful_stop_s !== 15 || !profile.stages.length
    || profile.stages.reduce((n,s) => n+s.duration_s,0) !== profile.duration_s
    || profile.duration_s > 300 || profile.stages.some(s => !Number.isInteger(s.target)
      || s.target < 1 || s.target > profile.safety.max_rate || s.duration_s < 1)) throw new Error('Unsafe profile');

const started = new Counter('session_started');
const completed = new Counter('session_completed');
const success = new Counter('session_success');
const failure = new Counter('session_failure');
const duration = new Trend('session_duration_ms', true);
const successfulDuration = new Trend('successful_session_duration_ms', true);
const failedDuration = new Trend('failed_session_duration_ms', true);
const epoch = new Gauge('scenario_epoch_ms');
export const options = {
  scenarios: { launch: { executor: 'ramping-arrival-rate', timeUnit: '1s',
    startRate: profile.start_rate, preAllocatedVUs: profile.vus, maxVUs: profile.vus,
    stages: profile.stages.map(s => ({ duration: `${s.duration_s}s`, target: s.target })),
    gracefulStop: '15s' } },
  maxRedirects: 0, noConnectionReuse: false, noVUConnectionReuse: false,
  discardResponseBodies: false, userAgent: 'OS-launch-experiment/1',
};

export default function () {
  const begin = Date.now();
  const elapsed = (begin - exec.scenario.startTime) / 1000;
  const cohort = String(Math.floor(elapsed / 10) * 10);
  let boundary = 0;
  const stage = profile.stages.find(s => { boundary += s.duration_s; return elapsed < boundary; });
  const tags = { cohort, stage: stage ? stage.name : 'drain' };
  epoch.add(exec.scenario.startTime);
  started.add(1, tags);
  const session = `${__ENV.RUN_ID}_${exec.scenario.iterationInTest}`;
  let reason = null;
  const base = `http://${ip}:8000`;
  function request(method, path, body, semantic) {
    const response = http.request(method, base + path, body,
      { timeout: '2s', redirects: 0, tags: { endpoint: path, ...tags },
        headers: { 'Content-Type': 'application/json', 'Accept': '*/*' } });
    let valid = false;
    try { valid = response.status === 200 && semantic(response); } catch (_) { valid = false; }
    check(response, { 'status and semantic contract': () => valid }, tags);
    if (!valid) reason = response.error_code === 1050 ? 'timeout'
      : response.status === 0 ? 'network' : response.status !== 200 ? 'http' : 'semantic';
    return valid;
  }
  try {
    if (request('GET', '/', null, r => r.body.includes(catalog.marker) && r.body.includes(catalog.title))
      && request('GET', '/product', null, r => {
        const v = r.json(); return v.sku === catalog.sku && v.price_cents === catalog.price_cents
          && v.title === catalog.title && v.currency === catalog.currency && v.available === true
          && JSON.stringify(v.features) === JSON.stringify(catalog.features);
      })
      && request('GET', '/availability', null, r => r.json().sku === catalog.sku && r.json().available === true)) {
      request('POST', '/reserve', JSON.stringify({session_id: session, sku: catalog.sku, quantity: 1}), r => {
        const v = r.json(); return v.session_id === session && v.sku === catalog.sku && v.quantity === 1
          && v.quoted_total_cents === catalog.price_cents && v.currency === catalog.currency && v.simulated === true;
      });
    }
  } catch (_) { reason = 'script'; }
  const wall = Date.now() - begin;
  completed.add(1, tags);
  duration.add(wall, tags);
  // Emit both outcome counters so a real zero is distinguishable from missing instrumentation.
  success.add(reason === null ? 1 : 0, tags);
  failure.add(reason === null ? 0 : 1, { ...tags, reason: reason || 'none' });
  if (reason === null) successfulDuration.add(wall, tags); else failedDuration.add(wall, tags);
}

export function handleSummary(data) {
  return { [__ENV.SUMMARY_PATH]: JSON.stringify(data, null, 2) };
}
