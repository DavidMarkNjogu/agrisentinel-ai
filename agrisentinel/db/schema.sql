-- PostgreSQL 16 + PostGIS 3. Run: psql -f db/schema.sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE users (
  id            BIGSERIAL PRIMARY KEY,
  role          TEXT NOT NULL CHECK (role IN ('farmer','officer','admin')),
  phone_e164    TEXT UNIQUE,
  password_hash TEXT,
  language      TEXT NOT NULL DEFAULT 'en',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE consents (
  user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
  purpose TEXT NOT NULL,                       -- e.g. 'sms_alerts','location','research'
  granted BOOLEAN NOT NULL,
  at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, purpose, at)
);

CREATE TABLE farms (
  id            BIGSERIAL PRIMARY KEY,
  owner_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name          TEXT NOT NULL,
  crop          TEXT NOT NULL DEFAULT 'maize',
  planting_date DATE NOT NULL,
  centroid      geography(Point,4326) NOT NULL,
  boundary      geography(Polygon,4326),
  area_ha       DOUBLE PRECISION GENERATED ALWAYS AS (ST_Area(boundary)/10000.0) STORED,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX farms_centroid_gix ON farms USING GIST (centroid);
CREATE INDEX farms_boundary_gix ON farms USING GIST (boundary);

CREATE TABLE risk_assessments (
  id           BIGSERIAL PRIMARY KEY,
  farm_id      BIGINT NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
  assessed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  stage        TEXT NOT NULL,
  farm_score   NUMERIC(5,1),
  farm_level   TEXT NOT NULL,
  completeness NUMERIC(3,2) NOT NULL,
  detail       JSONB NOT NULL,              -- hazards, factors, rule/version ids
  rules_version TEXT NOT NULL
);
CREATE INDEX risk_farm_time ON risk_assessments (farm_id, assessed_at DESC);

CREATE TABLE alerts (
  id         BIGSERIAL PRIMARY KEY,
  farm_id    BIGINT NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
  hazard     TEXT NOT NULL,
  level      TEXT NOT NULL,
  channel    TEXT NOT NULL CHECK (channel IN ('sms','push','dashboard')),
  status     TEXT NOT NULL DEFAULT 'queued',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE photo_diagnoses (
  id          BIGSERIAL PRIMARY KEY,
  farm_id     BIGINT NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
  object_key  TEXT NOT NULL,
  model_ver   TEXT NOT NULL,
  label       TEXT,                         -- NULL when the model abstained
  confidence  NUMERIC(4,3),
  abstained   BOOLEAN NOT NULL,
  officer_label TEXT,                       -- ground truth feedback loop
  taken_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE interventions (
  id          BIGSERIAL PRIMARY KEY,
  farm_id     BIGINT NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
  officer_id  BIGINT REFERENCES users(id),
  rec_id      TEXT,
  followed    BOOLEAN,
  notes       TEXT,
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Example: farms within 5 km of a point, latest score, officer priority list
-- SELECT f.id, f.name, r.farm_score
-- FROM farms f JOIN LATERAL (SELECT farm_score FROM risk_assessments
--      WHERE farm_id=f.id ORDER BY assessed_at DESC LIMIT 1) r ON true
-- WHERE ST_DWithin(f.centroid, ST_MakePoint(36.82,-1.29)::geography, 5000)
-- ORDER BY r.farm_score DESC NULLS LAST;
