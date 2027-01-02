-- 递归图谱查询：给定任意契约或耦合起点（例如 'SF-TERM-CTR-01' 量敏封缄），
-- 沿 ENFORCES / TRIGGERS / PROPAGATES_TO 递归追踪全部受影响的耦合与政策报错。

SET search_path TO sf_pqc, public;

WITH RECURSIVE blast_graph AS (
    SELECT
        t.term_code,
        t.term_name_zh,
        t.category::text AS category,
        0 AS hop,
        ARRAY[t.term_code]::varchar[] AS path_codes,
        t.term_name_zh::text AS path_zh
    FROM sf_glossary_terms t
    WHERE t.term_code = 'SF-TERM-CTR-01'

    UNION ALL

    SELECT
        nxt.term_code,
        nxt.term_name_zh,
        nxt.category::text,
        bg.hop + 1,
        bg.path_codes || nxt.term_code,
        bg.path_zh || ' -[' || r.relation_verb::text || ']-> ' || nxt.term_name_zh
    FROM blast_graph bg
    JOIN sf_entity_relations r ON r.from_term_code = bg.term_code
    JOIN sf_glossary_terms nxt ON nxt.term_code = r.to_term_code
    WHERE NOT (nxt.term_code = ANY(bg.path_codes))
      AND bg.hop < 5
)
SELECT hop, term_code, term_name_zh, category, path_zh
FROM blast_graph
ORDER BY hop, term_code;
