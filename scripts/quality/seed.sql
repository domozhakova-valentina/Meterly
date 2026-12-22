BEGIN;

CREATE TEMP TABLE perf_workspaces ON COMMIT DROP AS
SELECT w AS number, md5('meterly-perf-' || w)::uuid AS id
FROM generate_series(1, 100) AS w;

INSERT INTO workspaces (id, name, api_key_hash)
SELECT id, 'perf-' || number,
       encode(sha256(convert_to('meterly-perf-only-key-' || number, 'UTF8')), 'hex')
FROM perf_workspaces;

INSERT INTO customers (workspace_id, customer_id)
SELECT id, 'c' || customer
FROM perf_workspaces CROSS JOIN generate_series(1, 10) AS customer;

INSERT INTO meters (workspace_id, meter_code, unit)
SELECT id, 'm' || meter, 'request'
FROM perf_workspaces CROSS JOIN generate_series(1, 2) AS meter;

INSERT INTO quotas (workspace_id, customer_id, meter_code, limit_value)
SELECT id, 'c' || customer, 'm' || meter, 100
FROM perf_workspaces
CROSS JOIN generate_series(1, 10) AS customer
CROSS JOIN generate_series(1, 2) AS meter;

INSERT INTO usage_events (workspace_id, event_id, customer_id, meter_code, quantity, occurred_at)
SELECT id, format('seed-%s-%s-%s', customer, meter, event_number),
       'c' || customer, 'm' || meter, 1, date_trunc('month', now(), 'UTC')
FROM perf_workspaces
CROSS JOIN generate_series(1, 10) AS customer
CROSS JOIN generate_series(1, 2) AS meter
CROSS JOIN generate_series(1, 50) AS event_number;

COMMIT;
ANALYZE;

SELECT (SELECT count(*) FROM workspaces) AS workspaces,
       (SELECT count(*) FROM customers) AS customers,
       (SELECT count(*) FROM meters) AS meters,
       (SELECT count(*) FROM quotas) AS quotas,
       (SELECT count(*) FROM usage_events) AS events;
