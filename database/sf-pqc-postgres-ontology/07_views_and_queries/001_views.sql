SET search_path TO sf_pqc, public;

-- 视图 1：报错全量溯源宽表（联合新名词、政策口语、触发耦合与化解契约）
CREATE OR REPLACE VIEW v_error_full_provenance AS
SELECT
    e.policy_code,
    t.term_code,
    t.term_name_zh AS error_term_zh,
    t.term_name_en AS error_term_en,
    e.severity,
    e.spoken_title,
    e.spoken_reason,
    e.trace_origin,
    e.remediation,
    COALESCE(
        (SELECT string_agg(gt.term_name_zh, '、' ORDER BY gt.term_code)
         FROM sf_entity_relations r
         JOIN sf_glossary_terms gt ON gt.term_code = r.from_term_code
         WHERE r.to_term_code = e.term_code AND r.relation_verb = 'TRIGGERS'),
        '无'
    ) AS triggered_by_couplings,
    COALESCE(
        (SELECT string_agg(gt.term_name_zh, '、' ORDER BY gt.term_code)
         FROM sf_entity_relations r
         JOIN sf_glossary_terms gt ON gt.term_code = r.from_term_code
         WHERE r.to_term_code = e.term_code AND r.relation_verb = 'MITIGATES'),
        '无'
    ) AS mitigated_by_contracts
FROM sf_policy_errors e
JOIN sf_glossary_terms t ON t.term_code = e.term_code
ORDER BY e.policy_code;

-- 视图 2：耦合风险矩阵（查看每条耦合通道的强弱级别、直连报错与约束契约）
CREATE OR REPLACE VIEW v_coupling_risk_matrix AS
SELECT
    c.term_code,
    t.term_name_zh AS coupling_name_zh,
    c.source_layer,
    c.target_layer,
    c.bridge_protocol,
    c.strength,
    c.failure_blast_radius,
    COUNT(DISTINCT r_err.to_term_code) AS direct_error_count,
    COUNT(DISTINCT r_ctr.from_term_code) AS enforcing_contract_count
FROM sf_couplings c
JOIN sf_glossary_terms t ON t.term_code = c.term_code
LEFT JOIN sf_entity_relations r_err
       ON r_err.from_term_code = c.term_code AND r_err.relation_verb = 'TRIGGERS'
LEFT JOIN sf_entity_relations r_ctr
       ON r_ctr.to_term_code = c.term_code AND r_ctr.relation_verb = 'ENFORCES'
GROUP BY c.term_code, t.term_name_zh, c.source_layer, c.target_layer,
         c.bridge_protocol, c.strength, c.failure_blast_radius
ORDER BY c.strength, c.term_code;
