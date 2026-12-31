//! Rust 外部业务数据清洗引擎（纯 std + serde_json，零新增依赖）：
//! 支持 CSV、日志（.log）与文档（.md/.txt）的高速清洗、去重、级别过滤、PII 脱敏与分块。

use serde_json::{json, Value};
use std::{collections::HashSet, fs, path::Path};

#[derive(Debug, Clone)]
pub struct CleanOptions {
    pub data_type: String,  // "auto" | "csv" | "log" | "doc"
    pub min_level: String,  // "DEBUG" | "INFO" | "WARN" | "ERROR"
    pub redact_pii: bool,
    pub dedup: bool,
    pub max_chars: usize,
}

impl Default for CleanOptions {
    fn default() -> Self {
        Self {
            data_type: "auto".to_string(),
            min_level: "DEBUG".to_string(),
            redact_pii: false,
            dedup: true,
            max_chars: 4000,
        }
    }
}

impl CleanOptions {
    pub fn from_json(v: &Value) -> Self {
        let mut opts = Self::default();
        if let Some(s) = v["data_type"].as_str() {
            opts.data_type = s.to_ascii_lowercase();
        }
        if let Some(s) = v["min_level"].as_str() {
            opts.min_level = s.to_ascii_uppercase();
        }
        if let Some(b) = v["redact_pii"].as_bool() {
            opts.redact_pii = b;
        }
        if let Some(b) = v["dedup"].as_bool() {
            opts.dedup = b;
        }
        if let Some(n) = v["max_chars"].as_u64() {
            if n >= 200 {
                opts.max_chars = n as usize;
            }
        }
        opts
    }
}

/// 去除 ANSI 终端转义序列（如 \x1b[31m）。
fn strip_ansi(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == 0x1b && i + 1 < bytes.len() && bytes[i + 1] == b'[' {
            i += 2;
            while i < bytes.len() && !(bytes[i] >= 0x40 && bytes[i] <= 0x7e) {
                i += 1;
            }
            if i < bytes.len() {
                i += 1;
            }
        } else {
            out.push(bytes[i]);
            i += 1;
        }
    }
    String::from_utf8_lossy(&out).into_owned()
}

/// 轻量级零依赖 PII 脱敏（邮箱与连续 11 位及以上数字/手机号/证件号）。
fn redact_pii_text(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for (idx, token) in s.split(' ').enumerate() {
        if idx > 0 {
            out.push(' ');
        }
        if let Some(at) = token.find('@') {
            if at > 0 && token[at + 1..].contains('.') {
                out.push_str("[REDACTED_EMAIL]");
                continue;
            }
        }
        let digit_count = token.chars().filter(|c| c.is_ascii_digit()).count();
        if digit_count >= 11 && digit_count * 2 >= token.len() {
            out.push_str("[REDACTED_NUMBER]");
            continue;
        }
        out.push_str(token);
    }
    out
}

/// 简单但兼容双引号转义的 RFC4180 CSV 行解析器。
fn parse_csv_line(line: &str, delim: char) -> Vec<String> {
    let mut fields = Vec::new();
    let mut cur = String::new();
    let mut in_quotes = false;
    let chars: Vec<char> = line.chars().collect();
    let mut i = 0;
    while i < chars.len() {
        let ch = chars[i];
        if in_quotes {
            if ch == '"' {
                if i + 1 < chars.len() && chars[i + 1] == '"' {
                    cur.push('"');
                    i += 2;
                    continue;
                }
                in_quotes = false;
            } else {
                cur.push(ch);
            }
        } else if ch == '"' {
            in_quotes = true;
        } else if ch == delim {
            fields.push(cur.trim().to_string());
            cur.clear();
        } else {
            cur.push(ch);
        }
        i += 1;
    }
    fields.push(cur.trim().to_string());
    fields
}

fn format_csv_row(fields: &[String]) -> String {
    fields
        .iter()
        .map(|f| {
            if f.contains(',') || f.contains('"') || f.contains('\n') {
                format!("\"{}\"", f.replace('"', "\"\""))
            } else {
                f.clone()
            }
        })
        .collect::<Vec<_>>()
        .join(",")
}

fn clean_csv(raw: &str, opts: &CleanOptions) -> Value {
    let normalized = raw.trim_start_matches('\u{feff}').replace("\r\n", "\n");
    let lines: Vec<&str> = normalized.lines().collect();
    if lines.is_empty() {
        return json!({
            "ok": true,
            "engine": "rust",
            "data_type": "csv",
            "stats": {"raw_rows": 0, "valid_rows": 0, "duplicates_removed": 0, "malformed_rows": 0, "columns": []},
            "cleaned_text": "",
            "preview_rows": []
        });
    }

    let delim = if lines[0].contains('\t') && !lines[0].contains(',') {
        '\t'
    } else {
        ','
    };
    let headers = parse_csv_line(lines[0], delim);
    let col_count = headers.len();

    let mut seen: HashSet<String> = HashSet::new();
    let mut cleaned_rows: Vec<String> = vec![format_csv_row(&headers)];
    let mut preview_rows: Vec<Vec<String>> = Vec::new();
    let mut raw_rows = 0usize;
    let mut valid_rows = 0usize;
    let mut duplicates_removed = 0usize;
    let mut malformed_rows = 0usize;

    for line in lines.iter().skip(1) {
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        raw_rows += 1;
        let mut fields = parse_csv_line(trimmed, delim);
        if fields.len() != col_count {
            malformed_rows += 1;
            continue;
        }
        if opts.redact_pii {
            fields = fields.into_iter().map(|f| redact_pii_text(&f)).collect();
        }
        let serialized = format_csv_row(&fields);
        if opts.dedup && !seen.insert(serialized.clone()) {
            duplicates_removed += 1;
            continue;
        }
        valid_rows += 1;
        if preview_rows.len() < 5 {
            preview_rows.push(fields);
        }
        cleaned_rows.push(serialized);
    }

    json!({
        "ok": true,
        "engine": "rust",
        "data_type": "csv",
        "stats": {
            "raw_rows": raw_rows,
            "valid_rows": valid_rows,
            "duplicates_removed": duplicates_removed,
            "malformed_rows": malformed_rows,
            "columns": headers
        },
        "cleaned_text": cleaned_rows.join("\n"),
        "preview_rows": preview_rows
    })
}

fn level_rank(level: &str) -> u8 {
    match level {
        "ERROR" | "FATAL" | "CRITICAL" => 4,
        "WARN" | "WARNING" => 3,
        "INFO" => 2,
        _ => 1,
    }
}

fn detect_log_level(line: &str) -> &'static str {
    let up = line.to_ascii_uppercase();
    if up.contains("FATAL") || up.contains("CRITICAL") || up.contains("ERROR") {
        "ERROR"
    } else if up.contains("WARN") {
        "WARN"
    } else if up.contains("INFO") {
        "INFO"
    } else {
        "DEBUG"
    }
}

fn clean_log(raw: &str, opts: &CleanOptions) -> Value {
    let normalized = raw.trim_start_matches('\u{feff}').replace("\r\n", "\n");
    let min_rank = level_rank(&opts.min_level);

    let mut raw_lines = 0usize;
    let mut kept_lines = 0usize;
    let mut collapsed_duplicates = 0usize;
    let (mut err_cnt, mut warn_cnt, mut info_cnt, mut dbg_cnt) = (0usize, 0usize, 0usize, 0usize);

    let mut out_lines: Vec<String> = Vec::new();
    let mut last_line: Option<String> = None;
    let mut repeat_count: usize = 0;

    let flush_repeat = |out: &mut Vec<String>, last: &mut Option<String>, count: &mut usize| {
        if let Some(prev) = last.take() {
            if *count > 1 {
                out.push(format!("{prev}  [x{}]", *count));
            } else {
                out.push(prev);
            }
            *count = 0;
        }
    };

    for line in normalized.lines() {
        let stripped = strip_ansi(line).trim().to_string();
        if stripped.is_empty() {
            continue;
        }
        raw_lines += 1;
        let lvl = detect_log_level(&stripped);
        match lvl {
            "ERROR" => err_cnt += 1,
            "WARN" => warn_cnt += 1,
            "INFO" => info_cnt += 1,
            _ => dbg_cnt += 1,
        }
        if level_rank(lvl) < min_rank {
            continue;
        }
        let clean_line = if opts.redact_pii {
            redact_pii_text(&stripped)
        } else {
            stripped
        };
        if opts.dedup && last_line.as_deref() == Some(clean_line.as_str()) {
            repeat_count += 1;
            collapsed_duplicates += 1;
        } else {
            flush_repeat(&mut out_lines, &mut last_line, &mut repeat_count);
            last_line = Some(clean_line);
            repeat_count = 1;
            kept_lines += 1;
        }
    }
    flush_repeat(&mut out_lines, &mut last_line, &mut repeat_count);

    json!({
        "ok": true,
        "engine": "rust",
        "data_type": "log",
        "stats": {
            "raw_lines": raw_lines,
            "kept_lines": kept_lines,
            "collapsed_duplicates": collapsed_duplicates,
            "levels": {
                "ERROR": err_cnt,
                "WARN": warn_cnt,
                "INFO": info_cnt,
                "DEBUG": dbg_cnt
            },
            "min_level": opts.min_level
        },
        "cleaned_text": out_lines.join("\n")
    })
}

fn strip_simple_html_tags(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut in_tag = false;
    for ch in s.chars() {
        match ch {
            '<' => in_tag = true,
            '>' if in_tag => in_tag = false,
            _ if !in_tag => out.push(ch),
            _ => {}
        }
    }
    out
}

fn clean_doc(raw: &str, opts: &CleanOptions) -> Value {
    let normalized = raw
        .trim_start_matches('\u{feff}')
        .replace("\r\n", "\n")
        .replace('\u{3000}', " ");
    let no_html = strip_simple_html_tags(&normalized);

    let mut paragraphs: Vec<String> = Vec::new();
    let mut current: Vec<String> = Vec::new();
    let mut seen: HashSet<String> = HashSet::new();
    let mut duplicates_removed = 0usize;

    for line in no_html.lines() {
        let t = line.trim();
        if t.is_empty() {
            if !current.is_empty() {
                let para = current.join("\n");
                let para = if opts.redact_pii {
                    redact_pii_text(&para)
                } else {
                    para
                };
                if !opts.dedup || seen.insert(para.clone()) {
                    paragraphs.push(para);
                } else {
                    duplicates_removed += 1;
                }
                current.clear();
            }
        } else {
            current.push(t.to_string());
        }
    }
    if !current.is_empty() {
        let para = current.join("\n");
        let para = if opts.redact_pii {
            redact_pii_text(&para)
        } else {
            para
        };
        if !opts.dedup || seen.insert(para.clone()) {
            paragraphs.push(para);
        } else {
            duplicates_removed += 1;
        }
    }

    let cleaned_text = paragraphs.join("\n\n");
    let mut chunks: Vec<String> = Vec::new();
    let mut buf = String::new();
    for p in &paragraphs {
        if !buf.is_empty() && buf.chars().count() + p.chars().count() + 2 > opts.max_chars {
            chunks.push(buf.clone());
            buf.clear();
        }
        if !buf.is_empty() {
            buf.push_str("\n\n");
        }
        buf.push_str(p);
    }
    if !buf.is_empty() {
        chunks.push(buf);
    }

    json!({
        "ok": true,
        "engine": "rust",
        "data_type": "doc",
        "stats": {
            "raw_chars": raw.chars().count(),
            "cleaned_chars": cleaned_text.chars().count(),
            "paragraphs": paragraphs.len(),
            "duplicates_removed": duplicates_removed,
            "chunks_count": chunks.len()
        },
        "cleaned_text": cleaned_text,
        "chunks": chunks
    })
}

pub fn clean_text(raw: &str, opts: &CleanOptions) -> Value {
    match opts.data_type.as_str() {
        "csv" | "tsv" => clean_csv(raw, opts),
        "log" => clean_log(raw, opts),
        _ => clean_doc(raw, opts),
    }
}

pub fn clean_file(path: &Path, opts: &CleanOptions) -> Result<Value, String> {
    let raw = fs::read_to_string(path)
        .map_err(|e| format!("failed to read {}: {e}", path.display()))?;
    let mut effective = opts.clone();
    if effective.data_type == "auto" {
        let ext = path
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        effective.data_type = match ext.as_str() {
            "csv" | "tsv" => "csv".to_string(),
            "log" => "log".to_string(),
            _ => "doc".to_string(),
        };
    }
    let mut res = clean_text(&raw, &effective);
    res["source_path"] = json!(path.to_string_lossy());
    Ok(res)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn csv_cleaner_dedups_and_flags_malformed() {
        let raw = "name,email\nAlice,alice@example.com\nAlice,alice@example.com\nbad_row\n";
        let opts = CleanOptions {
            data_type: "csv".to_string(),
            redact_pii: true,
            dedup: true,
            ..Default::default()
        };
        let out = clean_text(raw, &opts);
        assert_eq!(out["stats"]["valid_rows"], 1);
        assert_eq!(out["stats"]["duplicates_removed"], 1);
        assert_eq!(out["stats"]["malformed_rows"], 1);
        assert!(out["cleaned_text"].as_str().unwrap().contains("[REDACTED_EMAIL]"));
    }

    #[test]
    fn log_cleaner_filters_level_and_collapses_repeats() {
        let raw = "\x1b[32mINFO start\x1b[0m\nERROR timeout\nERROR timeout\nWARN retry\n";
        let opts = CleanOptions {
            data_type: "log".to_string(),
            min_level: "WARN".to_string(),
            dedup: true,
            ..Default::default()
        };
        let out = clean_text(raw, &opts);
        assert_eq!(out["stats"]["kept_lines"], 2);
        assert_eq!(out["stats"]["collapsed_duplicates"], 1);
        assert!(out["cleaned_text"].as_str().unwrap().contains("[x2]"));
    }
}
