-- =============================================================================
-- AI Crop Doctor — PostgreSQL Database Schema
-- Target Region: Bihar, India (extensible to all states)
-- Tables: farmers, crops, fields, disease_detections, advisories,
--         alerts, knowledge_documents
-- =============================================================================

-- Optional extensions (enable in production PostgreSQL if installed):
-- CREATE EXTENSION IF NOT EXISTS postgis;
-- CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------------------------------
-- 1. Farmers (Accounts & Agronomist/Admin Users)
-- Privacy note: precise home coordinates are intentionally avoided; store
-- district-level coarse coordinates rounded to 2 decimal places (~1.1 km).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS farmers (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120) NOT NULL,
    email           VARCHAR(160) UNIQUE NOT NULL,
    phone           VARCHAR(24),
    password_hash   VARCHAR(256) NOT NULL,
    role            VARCHAR(20) NOT NULL DEFAULT 'farmer'
                    CHECK (role IN ('farmer', 'agronomist', 'admin')),
    district        VARCHAR(80) NOT NULL DEFAULT 'Patna',
    state           VARCHAR(80) NOT NULL DEFAULT 'Bihar',
    location_lat    NUMERIC(6, 2),
    location_lng    NUMERIC(7, 2),
    language        VARCHAR(16) NOT NULL DEFAULT 'hi'
                    CHECK (language IN ('hi', 'en', 'hindi', 'english')),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 2. Crops (Master Bihar / India Crop Catalog)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS crops (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(40) UNIQUE NOT NULL,
    name_en         VARCHAR(80) NOT NULL,
    name_hi         VARCHAR(80) NOT NULL,
    scientific_name VARCHAR(120),
    season          VARCHAR(40) NOT NULL DEFAULT 'Kharif/Rabi',
    major_districts TEXT,
    description_en  TEXT,
    description_hi  TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 3. Fields (Farmer Plots / Parcels)
-- Store optional GeoJSON boundary to work seamlessly with or without PostGIS.
-- If PostGIS is enabled, add: location_geom GEOMETRY(POLYGON, 4326)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fields (
    id              SERIAL PRIMARY KEY,
    farmer_id       INTEGER NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    crop_id         INTEGER REFERENCES crops(id) ON DELETE SET NULL,
    name            VARCHAR(120) NOT NULL,
    area_hectares   NUMERIC(10, 2) CHECK (area_hectares IS NULL OR area_hectares > 0),
    crop_type       VARCHAR(60) NOT NULL,
    district        VARCHAR(80) NOT NULL DEFAULT 'Patna',
    boundary_geojson TEXT,
    sowing_date     DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 4. Disease Detections (Screening Results & Human Verification Audit Trail)
-- Note: Screening output is advisory, NEVER a confirmed lab diagnosis unless
-- verified_status = 'verified' by an authorized agronomist/KVK officer.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS disease_detections (
    id                          SERIAL PRIMARY KEY,
    farmer_id                   INTEGER REFERENCES farmers(id) ON DELETE SET NULL,
    field_id                    INTEGER REFERENCES fields(id) ON DELETE SET NULL,
    crop_id                     INTEGER REFERENCES crops(id) ON DELETE SET NULL,
    crop_name                   VARCHAR(80) NOT NULL DEFAULT 'Unknown',
    district                    VARCHAR(80) NOT NULL DEFAULT 'Patna',
    disease_key                 VARCHAR(120) NOT NULL,
    disease_name                VARCHAR(160) NOT NULL,
    disease_name_hi             VARCHAR(160),
    confidence                  DOUBLE PRECISION NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    severity                    VARCHAR(24) NOT NULL DEFAULT 'unknown'
                                CHECK (severity IN ('healthy', 'low', 'moderate', 'high', 'critical', 'unknown')),
    is_uncertain                BOOLEAN NOT NULL DEFAULT FALSE,
    model_mode                  VARCHAR(32) NOT NULL DEFAULT 'demo'
                                CHECK (model_mode IN ('demo', 'trained_resnet50', 'trained_mobilenetv3', 'trained_custom')),
    model_version               VARCHAR(40) NOT NULL DEFAULT 'v1.0-demo',
    image_filename              VARCHAR(255) NOT NULL,
    image_url                   TEXT NOT NULL,
    symptoms_en                 TEXT,
    symptoms_hi                 TEXT,
    treatment_en                TEXT,
    treatment_hi                TEXT,
    prevention_en               TEXT,
    prevention_hi               TEXT,
    top_predictions_json        TEXT,
    visual_metrics_json         TEXT,
    citations_json              TEXT,
    weather_context_json        TEXT,
    agent_trace_json            TEXT,
    requires_human_verification BOOLEAN NOT NULL DEFAULT FALSE,
    verification_status         VARCHAR(24) NOT NULL DEFAULT 'auto'
                                CHECK (verification_status IN ('auto', 'pending', 'verified', 'flagged', 'overridden')),
    verified_by                 INTEGER REFERENCES farmers(id) ON DELETE SET NULL,
    verification_notes          TEXT,
    verified_at                 TIMESTAMPTZ,
    detected_at                 TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 5. Advisories (Farmer AI Assistant Q&A History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS advisories (
    id                  SERIAL PRIMARY KEY,
    farmer_id           INTEGER REFERENCES farmers(id) ON DELETE SET NULL,
    detection_id        INTEGER REFERENCES disease_detections(id) ON DELETE SET NULL,
    crop_context        VARCHAR(80),
    district            VARCHAR(80),
    question            TEXT NOT NULL,
    answer              TEXT NOT NULL,
    language            VARCHAR(16) NOT NULL DEFAULT 'hi',
    confidence          DOUBLE PRECISION DEFAULT 0.0 CHECK (confidence >= 0.0 AND confidence <= 1.0),
    needs_clarification BOOLEAN NOT NULL DEFAULT FALSE,
    llm_mode            VARCHAR(40) NOT NULL DEFAULT 'local_rag',
    sources_json        TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 6. Alerts (Weather, Disease Outbreak & Escalation Notifications)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alerts (
    id                          SERIAL PRIMARY KEY,
    farmer_id                   INTEGER REFERENCES farmers(id) ON DELETE SET NULL,
    detection_id                INTEGER REFERENCES disease_detections(id) ON DELETE SET NULL,
    district                    VARCHAR(80) NOT NULL DEFAULT 'Patna',
    crop_name                   VARCHAR(80),
    alert_type                  VARCHAR(50) NOT NULL,
    title_en                    VARCHAR(180) NOT NULL,
    title_hi                    VARCHAR(180),
    message_en                  TEXT NOT NULL,
    message_hi                  TEXT,
    severity                    VARCHAR(24) NOT NULL DEFAULT 'moderate'
                                CHECK (severity IN ('low', 'moderate', 'high', 'critical')),
    channel                     VARCHAR(32) NOT NULL DEFAULT 'in_app',
    requires_human_verification BOOLEAN NOT NULL DEFAULT FALSE,
    is_read                     BOOLEAN NOT NULL DEFAULT FALSE,
    sent_at                     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 7. Knowledge Documents (Verified RAG Agricultural Corpus)
-- Optional pgvector column: embedding vector(384)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id              SERIAL PRIMARY KEY,
    doc_key         VARCHAR(120) UNIQUE NOT NULL,
    crop            VARCHAR(80) NOT NULL,
    crop_hi         VARCHAR(80),
    disease_key     VARCHAR(120),
    title_en        VARCHAR(220) NOT NULL,
    title_hi        VARCHAR(220),
    source          VARCHAR(200) NOT NULL,
    source_url      TEXT,
    source_type     VARCHAR(80) NOT NULL DEFAULT 'ICAR / Government',
    region          VARCHAR(160) DEFAULT 'Bihar',
    keywords_json   TEXT,
    content_en      TEXT NOT NULL,
    content_hi      TEXT NOT NULL,
    is_verified     BOOLEAN NOT NULL DEFAULT TRUE,
    created_by      INTEGER REFERENCES farmers(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- Indexes for Query Performance
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_farmers_district      ON farmers(district);
CREATE INDEX IF NOT EXISTS idx_farmers_role          ON farmers(role);
CREATE INDEX IF NOT EXISTS idx_fields_farmer         ON fields(farmer_id);
CREATE INDEX IF NOT EXISTS idx_fields_crop           ON fields(crop_id);
CREATE INDEX IF NOT EXISTS idx_detections_farmer     ON disease_detections(farmer_id);
CREATE INDEX IF NOT EXISTS idx_detections_field      ON disease_detections(field_id);
CREATE INDEX IF NOT EXISTS idx_detections_date       ON disease_detections(detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_detections_severity   ON disease_detections(severity);
CREATE INDEX IF NOT EXISTS idx_detections_verify     ON disease_detections(verification_status);
CREATE INDEX IF NOT EXISTS idx_advisories_farmer     ON advisories(farmer_id);
CREATE INDEX IF NOT EXISTS idx_advisories_date       ON advisories(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_farmer         ON alerts(farmer_id);
CREATE INDEX IF NOT EXISTS idx_alerts_district       ON alerts(district);
CREATE INDEX IF NOT EXISTS idx_alerts_unread         ON alerts(is_read, sent_at DESC);
CREATE INDEX IF NOT EXISTS idx_knowledge_crop        ON knowledge_documents(crop);
CREATE INDEX IF NOT EXISTS idx_knowledge_disease     ON knowledge_documents(disease_key);

-- -----------------------------------------------------------------------------
-- Automatic updated_at trigger function
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_farmers_updated_at ON farmers;
CREATE TRIGGER trg_farmers_updated_at
    BEFORE UPDATE ON farmers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_fields_updated_at ON fields;
CREATE TRIGGER trg_fields_updated_at
    BEFORE UPDATE ON fields
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_knowledge_updated_at ON knowledge_documents;
CREATE TRIGGER trg_knowledge_updated_at
    BEFORE UPDATE ON knowledge_documents
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- Initial Seed: Major Bihar Priority Crops
-- -----------------------------------------------------------------------------
INSERT INTO crops (code, name_en, name_hi, scientific_name, season, major_districts, description_en, description_hi)
VALUES
    ('rice',   'Rice (Paddy)', 'धान',    'Oryza sativa',       'Kharif',      'Rohtas, Kaimur, Purnia, Darbhanga, Gaya, Patna', 'Primary staple crop of Bihar across Gangetic plains.', 'बिहार की प्रमुख खरीफ खाद्यान्न फसल।'),
    ('wheat',  'Wheat',        'गेहूँ',  'Triticum aestivum',  'Rabi',        'Rohtas, Bhojpur, Patna, Saran, East Champaran',  'Major rabi cereal crop monitored for yellow & brown rust.', 'प्रमुख रबी अनाज फसल, पीला रतुआ के प्रति संवेदनशील।'),
    ('potato', 'Potato',       'आलू',    'Solanum tuberosum',  'Rabi',        'Nalanda, Patna, Vaishali, Samastipur, Saran',    'High-value winter tuber crop vulnerable to late blight.', 'प्रमुख सर्दकालीन फसल, पछेती झुलसा से सुरक्षा आवश्यक।'),
    ('tomato', 'Tomato',       'टमाटर',  'Solanum lycopersicum','Rabi/Kharif','Patna, Nalanda, Vaishali, Bhagalpur, Gaya',      'Key smallholder vegetable crop across Bihar plains.', 'छोटे किसानों की प्रमुख सब्जी फसल।'),
    ('maize',  'Maize',        'मक्का',  'Zea mays',           'Rabi/Kharif', 'Purnia, Katihar, Khagaria, Begusarai, Samastipur','Bihar is one of India''s leading rabi maize producers.', 'सीमांचल व कोसी क्षेत्र की प्रमुख मक्का फसल।'),
    ('litchi', 'Litchi',       'लीची',   'Litchi chinensis',   'Perennial',   'Muzaffarpur, Vaishali, Samastipur, East Champaran','Famous GI-tagged Shahi Litchi orchards of North Bihar.', 'उत्तर बिहार की प्रसिद्ध जीआई-टैग शाही लीची।')
ON CONFLICT (code) DO NOTHING;
