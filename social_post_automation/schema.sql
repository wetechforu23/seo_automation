CREATE SCHEMA IF NOT EXISTS __SCHEMA__;

CREATE TABLE IF NOT EXISTS __SCHEMA__.__CUSTOMERS_TABLE__ (
    id BIGSERIAL PRIMARY KEY,
    customer_name TEXT NOT NULL UNIQUE,
    aliases JSONB NOT NULL DEFAULT '[]'::jsonb,
    business_type TEXT,
    websites JSONB NOT NULL DEFAULT '[]'::jsonb,
    services JSONB NOT NULL DEFAULT '[]'::jsonb,
    target_keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS __SCHEMA__.__CUSTOMER_LOCATIONS_TABLE__ (
    id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES __SCHEMA__.__CUSTOMERS_TABLE__(id) ON DELETE CASCADE,
    location_name TEXT,
    phone_e164 TEXT,
    address_line TEXT,
    city TEXT,
    state_code TEXT,
    postal_code TEXT,
    country_code TEXT DEFAULT 'US',
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_customer_locations_customer_id
    ON __SCHEMA__.__CUSTOMER_LOCATIONS_TABLE__(customer_id);

CREATE TABLE IF NOT EXISTS __SCHEMA__.processing_runs (
    id BIGSERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    selected_customer_name TEXT,
    run_status TEXT NOT NULL DEFAULT 'RUNNING',
    processed_count INTEGER NOT NULL DEFAULT 0,
    passed_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS __SCHEMA__.qc_rules (
    id BIGSERIAL PRIMARY KEY,
    rule_key TEXT NOT NULL UNIQUE,
    rule_name TEXT NOT NULL,
    rule_description TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS __SCHEMA__.__POSTS_TABLE__ (
    id BIGSERIAL PRIMARY KEY,
    run_id BIGINT REFERENCES __SCHEMA__.processing_runs(id) ON DELETE SET NULL,
    customer_id BIGINT REFERENCES __SCHEMA__.__CUSTOMERS_TABLE__(id) ON DELETE SET NULL,
    source_name TEXT NOT NULL,
    source_path TEXT,
    source_web_url TEXT,
    source_item_id TEXT,
    file_name TEXT NOT NULL,
    file_type TEXT,
    extracted_text TEXT,
    contact_text TEXT,
    detected_websites JSONB NOT NULL DEFAULT '[]'::jsonb,
    detected_phones JSONB NOT NULL DEFAULT '[]'::jsonb,
    destination_folder TEXT,
    destination_item_id TEXT,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_posts_customer_id
    ON __SCHEMA__.__POSTS_TABLE__(customer_id);

CREATE TABLE IF NOT EXISTS __SCHEMA__.__VERIFICATION_RESULTS_TABLE__ (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL REFERENCES __SCHEMA__.__POSTS_TABLE__(id) ON DELETE CASCADE,
    run_id BIGINT REFERENCES __SCHEMA__.processing_runs(id) ON DELETE SET NULL,
    customer_id BIGINT REFERENCES __SCHEMA__.__CUSTOMERS_TABLE__(id) ON DELETE SET NULL,
    overall_status TEXT NOT NULL CHECK (overall_status IN ('PASS', 'FAIL', 'REVIEW')),
    confidence_score NUMERIC(5,2) NOT NULL DEFAULT 0,
    business_name_ok BOOLEAN NOT NULL DEFAULT FALSE,
    business_type_ok BOOLEAN NOT NULL DEFAULT FALSE,
    website_ok BOOLEAN NOT NULL DEFAULT FALSE,
    services_ok BOOLEAN NOT NULL DEFAULT FALSE,
    keywords_ok BOOLEAN NOT NULL DEFAULT FALSE,
    locations_ok BOOLEAN NOT NULL DEFAULT FALSE,
    phones_ok BOOLEAN NOT NULL DEFAULT FALSE,
    addresses_ok BOOLEAN NOT NULL DEFAULT FALSE,
    matched_services JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_services JSONB NOT NULL DEFAULT '[]'::jsonb,
    matched_keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    failure_reason TEXT,
    error_message TEXT,
    notes JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_verification_results_post_id
    ON __SCHEMA__.__VERIFICATION_RESULTS_TABLE__(post_id);

CREATE INDEX IF NOT EXISTS idx_verification_results_customer_id
    ON __SCHEMA__.__VERIFICATION_RESULTS_TABLE__(customer_id);

ALTER TABLE __SCHEMA__.__POSTS_TABLE__
    ADD COLUMN IF NOT EXISTS run_id BIGINT REFERENCES __SCHEMA__.processing_runs(id) ON DELETE SET NULL;

ALTER TABLE __SCHEMA__.__POSTS_TABLE__
    ADD COLUMN IF NOT EXISTS source_web_url TEXT;

ALTER TABLE __SCHEMA__.__POSTS_TABLE__
    ADD COLUMN IF NOT EXISTS source_item_id TEXT;

ALTER TABLE __SCHEMA__.__POSTS_TABLE__
    ADD COLUMN IF NOT EXISTS destination_folder TEXT;

ALTER TABLE __SCHEMA__.__POSTS_TABLE__
    ADD COLUMN IF NOT EXISTS destination_item_id TEXT;

ALTER TABLE __SCHEMA__.__VERIFICATION_RESULTS_TABLE__
    ADD COLUMN IF NOT EXISTS run_id BIGINT REFERENCES __SCHEMA__.processing_runs(id) ON DELETE SET NULL;

ALTER TABLE __SCHEMA__.__VERIFICATION_RESULTS_TABLE__
    ADD COLUMN IF NOT EXISTS confidence_score NUMERIC(5,2) NOT NULL DEFAULT 0;

ALTER TABLE __SCHEMA__.__VERIFICATION_RESULTS_TABLE__
    ADD COLUMN IF NOT EXISTS failure_reason TEXT;

ALTER TABLE __SCHEMA__.__VERIFICATION_RESULTS_TABLE__
    ADD COLUMN IF NOT EXISTS error_message TEXT;

INSERT INTO __SCHEMA__.qc_rules (rule_key, rule_name, rule_description, is_active)
VALUES (
    'address_city_state_short_match',
    'Address City + State Match',
    'Address validation passes when the creative contains the location city name and the two-letter state code, even if street and ZIP are missing.',
    TRUE
)
ON CONFLICT (rule_key) DO UPDATE SET
    rule_name = EXCLUDED.rule_name,
    rule_description = EXCLUDED.rule_description,
    is_active = EXCLUDED.is_active,
    updated_at = NOW();
