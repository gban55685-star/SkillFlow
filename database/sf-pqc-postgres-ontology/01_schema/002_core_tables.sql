-- Step 2: Core Normalized Tables with Foreign Keys, Check Constraints, and Indexes

SET search_path TO sf_pqc, public;

-- 1. 统一新名词词典总表（报错 / 耦合 / 契约 的单一语义锚点）
CREATE TABLE IF NOT EXISTS sf_glossary_terms (
    term_code               VARCHAR(32) PRIMARY KEY,
    term_name_zh            VARCHAR(64) NOT NULL UNIQUE,
    term_name_en            VARCHAR(96) NOT NULL UNIQUE,
    category                term_category NOT NULL,
    formal_definition       TEXT NOT NULL,
    plain_policy_explanation TEXT NOT NULL,
    owner_layer             VARCHAR(64) NOT NULL,
    metadata                JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 跨语言 / 跨层耦合定义表
CREATE TABLE IF NOT EXISTS sf_couplings (
    term_code               VARCHAR(32) PRIMARY KEY
                            REFERENCES sf_glossary_terms(term_code) ON DELETE CASCADE,
    source_layer            VARCHAR(64) NOT NULL,
    target_layer            VARCHAR(64) NOT NULL,
    bridge_protocol         VARCHAR(64) NOT NULL,
    strength                coupling_strength NOT NULL,
    failure_blast_radius    TEXT NOT NULL
);

-- 3. 契约与核心实体定义表
CREATE TABLE IF NOT EXISTS sf_contracts (
    term_code               VARCHAR(32) PRIMARY KEY
                            REFERENCES sf_glossary_terms(term_code) ON DELETE CASCADE,
    canonical_ref           VARCHAR(128) NOT NULL,
    spec_version            VARCHAR(16) NOT NULL,
    wire_format             VARCHAR(32) NOT NULL,
    digest_bound            BOOLEAN NOT NULL DEFAULT TRUE
);

-- 4. 政策口语规范报错溯源表
CREATE TABLE IF NOT EXISTS sf_policy_errors (
    policy_code             VARCHAR(16) PRIMARY KEY,
    term_code               VARCHAR(32) NOT NULL UNIQUE
                            REFERENCES sf_glossary_terms(term_code) ON DELETE CASCADE,
    severity                severity_level NOT NULL,
    spoken_title            VARCHAR(64) NOT NULL,
    spoken_reason           TEXT NOT NULL,
    trace_origin            VARCHAR(128) NOT NULL,
    remediation             TEXT NOT NULL
);

-- 5. 契约 <-> 耦合 <-> 报错 相互关系有向图谱边表
CREATE TABLE IF NOT EXISTS sf_entity_relations (
    relation_id             BIGSERIAL PRIMARY KEY,
    from_term_code          VARCHAR(32) NOT NULL
                            REFERENCES sf_glossary_terms(term_code) ON DELETE CASCADE,
    relation_verb           relation_verb NOT NULL,
    to_term_code            VARCHAR(32) NOT NULL
                            REFERENCES sf_glossary_terms(term_code) ON DELETE CASCADE,
    rationale               TEXT NOT NULL,
    weight                  SMALLINT NOT NULL CHECK (weight BETWEEN 1 AND 10),
    UNIQUE (from_term_code, relation_verb, to_term_code)
);

-- 6. 实时可视索引审计日志落库表（对接 Python/Go/Vue 索引流）
CREATE TABLE IF NOT EXISTS sf_visual_audit_logs (
    index_id                VARCHAR(24) PRIMARY KEY,
    trace_id                VARCHAR(64) NOT NULL,
    occurred_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    stage                   VARCHAR(16) NOT NULL CHECK (stage IN ('INGRESS','ALIGN','VERIFY','EXEC','UPGRADE')),
    outcome                 VARCHAR(8) NOT NULL CHECK (outcome IN ('PASS','BLOCK')),
    principal_id            VARCHAR(96) NOT NULL,
    schema_id               VARCHAR(96) NOT NULL,
    alg                     VARCHAR(64) NOT NULL,
    envelope_hash_prefix    CHAR(12) NOT NULL,
    parent_hash_prefixes    JSONB NOT NULL DEFAULT '[]'::jsonb,
    policy_code             VARCHAR(16) REFERENCES sf_policy_errors(policy_code)
);

CREATE INDEX IF NOT EXISTS idx_glossary_category ON sf_glossary_terms(category);
CREATE INDEX IF NOT EXISTS idx_relations_from ON sf_entity_relations(from_term_code, relation_verb);
CREATE INDEX IF NOT EXISTS idx_relations_to ON sf_entity_relations(to_term_code, relation_verb);
CREATE INDEX IF NOT EXISTS idx_audit_policy ON sf_visual_audit_logs(policy_code, occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_parents_gin ON sf_visual_audit_logs USING GIN (parent_hash_prefixes);
