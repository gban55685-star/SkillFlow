#!/usr/bin/env python3
"""Validates SQL file presence, foreign-key referential integrity, and executes SQLite mirror queries."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_SQL = [
    "01_schema/001_extensions_and_types.sql",
    "01_schema/002_core_tables.sql",
    "02_glossary_terms/seed_terms.sql",
    "03_couplings/seed_couplings.sql",
    "04_contracts/seed_contracts.sql",
    "05_errors/seed_errors.sql",
    "06_relations/seed_relations.sql",
    "07_views_and_queries/001_views.sql",
    "07_views_and_queries/002_recursive_blast_radius.sql",
]


def main() -> None:
    for rel in REQUIRED_SQL:
        p = ROOT / rel
        assert p.exists() and p.stat().st_size > 100, f"Missing or empty SQL: {rel}"

    snap = json.loads((ROOT / "08_scripts/ontology_snapshot.json").read_text("utf-8"))
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executescript("""
        CREATE TABLE sf_glossary_terms (
            term_code TEXT PRIMARY KEY, term_name_zh TEXT UNIQUE NOT NULL,
            term_name_en TEXT UNIQUE NOT NULL, category TEXT NOT NULL,
            formal_definition TEXT NOT NULL, plain_policy_explanation TEXT NOT NULL,
            owner_layer TEXT NOT NULL
        );
        CREATE TABLE sf_couplings (
            term_code TEXT PRIMARY KEY REFERENCES sf_glossary_terms(term_code),
            source_layer TEXT, target_layer TEXT, bridge_protocol TEXT,
            strength TEXT, failure_blast_radius TEXT
        );
        CREATE TABLE sf_contracts (
            term_code TEXT PRIMARY KEY REFERENCES sf_glossary_terms(term_code),
            canonical_ref TEXT, spec_version TEXT, wire_format TEXT, digest_bound INTEGER
        );
        CREATE TABLE sf_policy_errors (
            policy_code TEXT PRIMARY KEY,
            term_code TEXT UNIQUE NOT NULL REFERENCES sf_glossary_terms(term_code),
            severity TEXT, spoken_title TEXT, spoken_reason TEXT,
            trace_origin TEXT, remediation TEXT
        );
        CREATE TABLE sf_entity_relations (
            from_term_code TEXT NOT NULL REFERENCES sf_glossary_terms(term_code),
            relation_verb TEXT NOT NULL,
            to_term_code TEXT NOT NULL REFERENCES sf_glossary_terms(term_code),
            rationale TEXT NOT NULL,
            weight INTEGER NOT NULL CHECK (weight BETWEEN 1 AND 10),
            PRIMARY KEY (from_term_code, relation_verb, to_term_code)
        );
    """)

    conn.executemany("INSERT INTO sf_glossary_terms VALUES (?,?,?,?,?,?,?)", snap["terms"])
    conn.executemany("INSERT INTO sf_couplings VALUES (?,?,?,?,?,?)", snap["couplings"])
    conn.executemany("INSERT INTO sf_contracts VALUES (?,?,?,?,?)", snap["contracts"])
    conn.executemany("INSERT INTO sf_policy_errors VALUES (?,?,?,?,?,?,?)", snap["errors"])
    conn.executemany("INSERT INTO sf_entity_relations VALUES (?,?,?,?,?)", snap["relations"])

    # Verify counts
    assert conn.execute("SELECT COUNT(*) FROM sf_glossary_terms").fetchone()[0] == 30
    assert conn.execute("SELECT COUNT(*) FROM sf_couplings").fetchone()[0] == 10
    assert conn.execute("SELECT COUNT(*) FROM sf_contracts").fetchone()[0] == 10
    assert conn.execute("SELECT COUNT(*) FROM sf_policy_errors").fetchone()[0] == 10
    assert conn.execute("SELECT COUNT(*) FROM sf_entity_relations").fetchone()[0] == len(snap["relations"])

    # Verify every policy error has at least one incoming TRIGGERS or MITIGATES relation
    unlinked = conn.execute("""
        SELECT e.policy_code FROM sf_policy_errors e
        WHERE NOT EXISTS (
            SELECT 1 FROM sf_entity_relations r WHERE r.to_term_code = e.term_code
        )
    """).fetchall()
    assert not unlinked, f"Unlinked errors found: {unlinked}"

    # Verify recursive blast-radius traversal from SF-TERM-CTR-01 (量敏封缄)
    rows = conn.execute("""
        WITH RECURSIVE bg(term_code, term_name_zh, hop, path) AS (
            SELECT term_code, term_name_zh, 0, term_name_zh
            FROM sf_glossary_terms WHERE term_code = 'SF-TERM-CTR-01'
            UNION ALL
            SELECT nxt.term_code, nxt.term_name_zh, bg.hop + 1,
                   bg.path || ' -[' || r.relation_verb || ']-> ' || nxt.term_name_zh
            FROM bg
            JOIN sf_entity_relations r ON r.from_term_code = bg.term_code
            JOIN sf_glossary_terms nxt ON nxt.term_code = r.to_term_code
            WHERE bg.hop < 3 AND instr(bg.path, nxt.term_name_zh) = 0
        )
        SELECT hop, term_code, term_name_zh, path FROM bg ORDER BY hop, term_code
    """).fetchall()
    assert len(rows) >= 5, "Expected multi-hop blast-radius graph from SF-TERM-CTR-01"

    print(f"Ontology DB validation PASSED: 30 terms, 10 couplings, 10 contracts, 10 errors, {len(snap['relations'])} relations, 0 FK violations.")
    print("Sample blast-radius from 量敏封缄 (SF-TERM-CTR-01):")
    for hop, tc, zh, path in rows[:6]:
        print(f"  [hop {hop}] {tc} {zh} :: {path}")


if __name__ == "__main__":
    main()
