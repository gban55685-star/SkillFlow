-- SkillFlow-PQC v3.2.0 PostgreSQL Ontology & Provenance Database
-- Step 1: Schema, Extensions, and Domain ENUM Types

CREATE SCHEMA IF NOT EXISTS sf_pqc;
SET search_path TO sf_pqc, public;

DO $$ BEGIN
    CREATE TYPE term_category AS ENUM ('ERROR', 'COUPLING', 'CONTRACT');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE coupling_strength AS ENUM ('TIGHT', 'MEDIUM', 'LOOSE');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE severity_level AS ENUM ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE relation_verb AS ENUM (
        'ENFORCES',       -- 契约强制约束耦合通道
        'TRIGGERS',       -- 耦合失效触发政策报错
        'MITIGATES',      -- 契约机制化解/阻断某类报错
        'PROPAGATES_TO',  -- 上游报错向下游传导扩散
        'VALIDATES',      -- 基准集校验契约一致性
        'AUDITS',         -- 清单审计契约覆盖率
        'RECORDS',        -- 日志引用记录词典条目
        'INDEXES'         -- 可视索引关联报错事件
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
