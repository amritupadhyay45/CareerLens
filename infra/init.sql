CREATE EXTENSION IF NOT EXISTS vector;

-- Dedicated database for the backend test suite, kept separate from dev data.
SELECT 'CREATE DATABASE careerlens_test OWNER careerlens'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'careerlens_test')\gexec

\connect careerlens_test
CREATE EXTENSION IF NOT EXISTS vector;
