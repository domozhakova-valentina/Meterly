import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const base = 'http://api:8000';
const phase = __ENV.PHASE || 'measure';
const duration = phase === 'warmup' ? '2m' : '10m';
const latency = new Trend('meterly_success_ms', true);
const serverErrors = new Rate('meterly_5xx');
const transportErrors = new Rate('meterly_transport_error');

function scenario(handler, rate) {
  return {
    executor: 'constant-arrival-rate', exec: handler, rate, timeUnit: '1s',
    duration, preAllocatedVUs: 10, maxVUs: 30, gracefulStop: '10s',
  };
}

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ['avg', 'med', 'p(95)', 'max'],
  scenarios: {
    ingest: scenario('ingest', 5),
    usage: scenario('usage', 3),
    quota: scenario('quota', 2),
  },
  thresholds: phase === 'warmup' ? {
    checks: ['rate==1'],
    dropped_iterations: ['count==0'],
  } : {
    'meterly_success_ms{operation:ingest}': ['p(95)<=500'],
    'meterly_success_ms{operation:usage}': ['p(95)<=300'],
    'meterly_success_ms{operation:quota}': ['p(95)<=300'],
    meterly_5xx: ['rate<0.01'],
    meterly_transport_error: ['rate==0'],
    dropped_iterations: ['count==0'],
  },
};

function target(offset) {
  const i = exec.scenario.iterationInTest;
  const pair = (i * 137 + offset) % 2000;
  const workspace = pair % 100 + 1;
  return {
    i,
    customer: `c${Math.floor(pair / 100) % 10 + 1}`,
    meter: `m${Math.floor(pair / 1000) + 1}`,
    params: {
      headers: { 'X-API-Key': `meterly-perf-only-key-${workspace}`, 'Content-Type': 'application/json' },
      redirects: 0, timeout: '5s',
    },
  };
}

function record(response, operation, expectedStatus) {
  const success = response.status === expectedStatus;
  check(response, { [`${operation} returned ${expectedStatus}`]: () => success });
  serverErrors.add(response.status >= 500 && response.status < 600);
  transportErrors.add(response.status === 0);
  if (success) latency.add(response.timings.duration, { operation });
}

export function ingest() {
  const t = target(0);
  const event = {
    event_id: `perf-${phase}-${t.i}`,
    customer_id: t.customer, meter_code: t.meter,
    quantity: 1, timestamp: new Date().toISOString(),
  };
  t.params.tags = { name: 'POST /v1/events' };
  record(http.post(`${base}/v1/events`, JSON.stringify(event), t.params), 'ingest', 201);
}

export function usage() {
  const t = target(371);
  const month = new Date().toISOString().slice(0, 7);
  t.params.tags = { name: 'GET /v1/usage' };
  record(http.get(`${base}/v1/usage?customer_id=${t.customer}&meter_code=${t.meter}&month=${month}`, t.params), 'usage', 200);
}

export function quota() {
  const t = target(743);
  t.params.tags = { name: 'GET /v1/quotas/:customer/:meter/status' };
  record(http.get(`${base}/v1/quotas/${t.customer}/${t.meter}/status`, t.params), 'quota', 200);
}
