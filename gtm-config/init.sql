-- init.sql - Database initialization script
-- This script runs automatically when PostgreSQL container starts for the first time

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create the gtm_po database
-- Note: In Docker, the main database is already created via POSTGRES_DB env var
-- So we just need to set up the user and permissions

-- The crawluser will be created via POSTGRES_USER env var, but let's ensure permissions

-- Grant schema permissions to the user
GRANT USAGE ON SCHEMA public TO crawluser;
GRANT CREATE ON SCHEMA public TO crawluser;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO crawluser;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO crawluser;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO crawluser;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO crawluser;

-- Log successful setup
\echo 'Database initialization completed successfully'

-- Initialize database tables
CREATE TABLE IF NOT EXISTS onboarding_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain VARCHAR NOT NULL,
    job_id VARCHAR,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE,
    configuration JSONB
);

CREATE TABLE IF NOT EXISTS response (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id VARCHAR PRIMARY KEY,
    response JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS system_configuration (
    id SERIAL PRIMARY KEY,
    configuration JSONB NOT NULL,
    version VARCHAR(64)
);

-- New tables for crawl and extraction results
CREATE TABLE IF NOT EXISTS crawl_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    url VARCHAR NOT NULL,
    job_id VARCHAR,
    title VARCHAR,
    content TEXT,
    raw_html TEXT,
    status_code INTEGER,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS extraction_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    url VARCHAR NOT NULL,
    job_id VARCHAR,
    extracted_data JSONB,
    justification TEXT,
    extraction_method VARCHAR,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_onboarding_requests_job_id ON onboarding_requests(job_id);
CREATE INDEX IF NOT EXISTS idx_response_job_id ON response(job_id);
CREATE INDEX IF NOT EXISTS idx_system_configuration_version ON system_configuration(version);
CREATE INDEX IF NOT EXISTS idx_crawl_results_url ON crawl_results(url);
CREATE INDEX IF NOT EXISTS idx_crawl_results_job_id ON crawl_results(job_id);
CREATE INDEX IF NOT EXISTS idx_extraction_results_url ON extraction_results(url);
CREATE INDEX IF NOT EXISTS idx_extraction_results_job_id ON extraction_results(job_id);
