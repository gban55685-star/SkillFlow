//! SkillFlow Rust 数据处理引擎：
//! 提供零新增外部依赖（仅依赖 std + serde_json）的高性能 SHA-256 完整性校验、
//! skillflow/v2 包结构与 DAG 拓扑验证、执行计划生成以及本地 data.json 统计/转换。

use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fs,
    path::{Path, PathBuf},
};

const MAX_FILES: usize = 512;
const MAX_SINGLE_FILE_BYTES: u64 = 8 * 1024 * 1024;
const MAX_TOTAL_BYTES: u64 = 32 * 1024 * 1024;
const MAX_INLINE_ASSET_BYTES: usize = 16 * 1024;
const MAX_TOTAL_INLINE_BYTES: usize = 128 * 1024;

/// 纯 Rust 实现的 FIPS 180-4 SHA-256，避免引入额外 crate 破坏 Cargo.lock。
pub fn sha256_hex(data: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4,
        0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
        0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f,
        0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
        0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
        0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
        0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
        0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
        0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
        0x5be0cd19,
    ];

    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut msg = Vec::with_capacity(data.len() + 72);
    msg.extend_from_slice(data);
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([
                chunk[i * 4],
                chunk[i * 4 + 1],
                chunk[i * 4 + 2],
                chunk[i * 4 + 3],
            ]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }

        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);

            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }

        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }

    let mut out = String::with_capacity(64);
    for word in h {
        out.push_str(&format!("{word:08x}"));
    }
    out
}

fn collect_package_files(root: &Path) -> Result<BTreeMap<String, PathBuf>, String> {
    if !root.is_dir() {
        return Err(format!("package directory not found: {}", root.display()));
    }
    let mut files = BTreeMap::new();
    let mut stack = vec![root.to_path_buf()];
    while let Some(dir) = stack.pop() {
        let entries = fs::read_dir(&dir)
            .map_err(|e| format!("failed to read directory {}: {e}", dir.display()))?;
        for entry_res in entries {
            let entry = entry_res.map_err(|e| format!("failed to read dir entry: {e}"))?;
            let path = entry.path();
            let meta = fs::symlink_metadata(&path)
                .map_err(|e| format!("failed to stat {}: {e}", path.display()))?;
            if meta.file_type().is_symlink() {
                return Err(format!("unexpected symbolic link: {}", path.display()));
            }
            if meta.is_dir() {
                stack.push(path);
            } else if meta.is_file() {
                let rel = path
                    .strip_prefix(root)
                    .map_err(|e| format!("path strip error: {e}"))?
                    .to_string_lossy()
                    .replace('\\', "/");
                files.insert(rel, path);
            } else {
                return Err(format!("unexpected filesystem entry: {}", path.display()));
            }
        }
    }
    Ok(files)
}

struct VerifiedPackage {
    workflow: Value,
    modules: HashMap<String, Value>,
    files: BTreeMap<String, PathBuf>,
    total_bytes: u64,
}

fn verify_package_internal(root: &Path) -> Result<VerifiedPackage, String> {
    let mut files = collect_package_files(root)?;
    let manifest_path = files
        .remove("manifest.json")
        .ok_or_else(|| "missing manifest.json".to_string())?;
    let manifest_raw = fs::read_to_string(&manifest_path)
        .map_err(|e| format!("failed to read manifest.json: {e}"))?;
    let manifest: Value = serde_json::from_str(&manifest_raw)
        .map_err(|e| format!("invalid manifest.json: {e}"))?;

    if manifest["format"].as_str() != Some("skillflow-manifest/v1") {
        return Err("unsupported manifest format".to_string());
    }
    let records = manifest["files"]
        .as_array()
        .ok_or_else(|| "manifest.files must be an array".to_string())?;
    if records.len() > MAX_FILES || records.len() != files.len() {
        return Err("missing, unexpected, or too many files in manifest".to_string());
    }

    let mut seen_paths = HashSet::new();
    let mut total_bytes: u64 = 0;
    for rec in records {
        let rel = rec["path"]
            .as_str()
            .ok_or_else(|| "manifest entry missing path".to_string())?;
        let expected_bytes = rec["bytes"]
            .as_u64()
            .ok_or_else(|| format!("manifest entry missing bytes: {rel}"))?;
        let expected_sha = rec["sha256"]
            .as_str()
            .ok_or_else(|| format!("manifest entry missing sha256: {rel}"))?;
        if !seen_paths.insert(rel.to_string()) {
            return Err(format!("duplicate manifest path: {rel}"));
        }
        let disk_path = files
            .get(rel)
            .ok_or_else(|| format!("manifest file missing on disk: {rel}"))?;
        let data = fs::read(disk_path)
            .map_err(|e| format!("failed to read {rel}: {e}"))?;
        let actual_bytes = data.len() as u64;
        total_bytes = total_bytes.saturating_add(actual_bytes);
        if actual_bytes != expected_bytes
            || actual_bytes > MAX_SINGLE_FILE_BYTES
            || total_bytes > MAX_TOTAL_BYTES
        {
            return Err(format!("size mismatch or limit exceeded: {rel}"));
        }
        let actual_sha = sha256_hex(&data);
        if actual_sha != expected_sha {
            return Err(format!(
                "sha256 checksum mismatch for {rel}: expected {expected_sha}, got {actual_sha}"
            ));
        }
    }

    if !files.contains_key("SKILL.md") || !files.contains_key("PROMPT.txt") {
        return Err("package missing required SKILL.md or PROMPT.txt".to_string());
    }
    let wf_path = files
        .get("workflow.json")
        .ok_or_else(|| "package missing workflow.json".to_string())?;
    let wf_raw = fs::read_to_string(wf_path)
        .map_err(|e| format!("failed to read workflow.json: {e}"))?;
    let workflow: Value =
        serde_json::from_str(&wf_raw).map_err(|e| format!("invalid workflow.json: {e}"))?;
    if workflow["format"].as_str() != Some("skillflow/v2") {
        return Err("unsupported workflow.json format (expected skillflow/v2)".to_string());
    }

    let modules_arr = workflow["modules"]
        .as_array()
        .ok_or_else(|| "workflow.modules must be an array".to_string())?;
    if modules_arr.is_empty() {
        return Err("workflow.modules cannot be empty".to_string());
    }
    let mut modules = HashMap::new();
    for m in modules_arr {
        let key = m["key"]
            .as_str()
            .ok_or_else(|| "module missing key".to_string())?;
        let entry = m["entry"]
            .as_str()
            .ok_or_else(|| format!("module {key} missing entry"))?;
        let expected_entry = format!("references/modules/{key}/SKILL.md");
        if entry != expected_entry || !files.contains_key(entry) {
            return Err(format!("broken module reference: {key} -> {entry}"));
        }
        if modules.insert(key.to_string(), m.clone()).is_some() {
            return Err(format!("duplicate module key: {key}"));
        }
    }

    let steps = workflow["steps"]
        .as_array()
        .ok_or_else(|| "workflow.steps must be an array".to_string())?;
    if steps.len() <= 1 || steps.len() > 200 {
        return Err(format!("bad workflow step count: {}", steps.len()));
    }

    let mut reachable: HashSet<usize> = HashSet::from([1]);
    for (idx, step) in steps.iter().enumerate() {
        let expected_id = idx + 1;
        let step_id = step["id"]
            .as_u64()
            .ok_or_else(|| format!("step at index {idx} missing numeric id"))?
            as usize;
        let kind = step["type"]
            .as_str()
            .ok_or_else(|| format!("step {expected_id} missing type"))?;
        if step_id != expected_id
            || !reachable.contains(&expected_id)
            || (kind == "start") != (expected_id == 1)
            || !matches!(kind, "start" | "skill" | "branch" | "end")
        {
            return Err(format!("bad step or unreachable node at step {expected_id}"));
        }
        if kind == "skill" {
            let mod_key = step["module"]
                .as_str()
                .ok_or_else(|| format!("skill step {expected_id} missing module"))?;
            if !modules.contains_key(mod_key) {
                return Err(format!("step {expected_id} references unknown module {mod_key}"));
            }
        }
        let next = step["next"]
            .as_array()
            .ok_or_else(|| format!("step {expected_id} missing next array"))?;
        let mut targets = HashSet::new();
        for edge in next {
            let to = edge["to"]
                .as_u64()
                .ok_or_else(|| format!("edge in step {expected_id} missing numeric target"))?
                as usize;
            if to <= expected_id || to > steps.len() || !targets.insert(to) {
                return Err(format!(
                    "bad edge (cycle, backward, out-of-range, or duplicate) at step {expected_id} -> {to}"
                ));
            }
            reachable.insert(to);
        }
        if kind == "end" && !next.is_empty() {
            return Err(format!("end step {expected_id} must not have outgoing edges"));
        }
        if kind == "branch" {
            let label = step["label"].as_str().unwrap_or("").trim();
            if label.is_empty() || next.len() < 2 {
                return Err(format!("invalid branch step {expected_id}"));
            }
            let mut branch_labels = HashSet::new();
            for edge in next {
                let elabel = edge["label"].as_str().unwrap_or("").trim().to_lowercase();
                if elabel.is_empty() || !branch_labels.insert(elabel) {
                    return Err(format!(
                        "branch step {expected_id} has empty or duplicate edge label"
                    ));
                }
            }
        }
    }

    Ok(VerifiedPackage {
        workflow,
        modules,
        files,
        total_bytes,
    })
}

pub fn validate_package(root: &Path) -> Result<Value, String> {
    let pkg = verify_package_internal(root)?;
    Ok(json!({
        "ok": true,
        "engine": "rust",
        "files_count": pkg.files.len(),
        "total_bytes": pkg.total_bytes,
        "modules_count": pkg.modules.len(),
        "steps_count": pkg.workflow["steps"].as_array().map(|s| s.len()).unwrap_or(0),
        "workflow_name": pkg.workflow["name"].as_str().unwrap_or(""),
        "slug": pkg.workflow["slug"].as_str().unwrap_or(""),
        "description": pkg.workflow["description"].as_str().unwrap_or("")
    }))
}

pub fn plan_package(root: &Path, choices: &HashMap<usize, String>) -> Result<Value, String> {
    let pkg = verify_package_internal(root)?;
    let steps = pkg.workflow["steps"]
        .as_array()
        .ok_or_else(|| "missing steps".to_string())?;

    let mut remaining_choices = choices.clone();
    let mut active: HashSet<usize> = HashSet::from([1]);
    let mut plan_steps: Vec<Value> = Vec::new();
    let mut included_modules: HashMap<String, Value> = HashMap::new();
    let mut remaining_inline = MAX_TOTAL_INLINE_BYTES;

    for step in steps {
        let id = step["id"].as_u64().unwrap_or(0) as usize;
        if !active.contains(&id) {
            continue;
        }
        let kind = step["type"].as_str().unwrap_or("");
        let label = step["label"].as_str().unwrap_or("");
        let note = step["note"].as_str().unwrap_or("");
        let edges = step["next"].as_array().cloned().unwrap_or_default();

        let mut selected_edges = edges.clone();
        let mut chosen_branch: Option<String> = None;

        if kind == "branch" {
            let options: Vec<String> = edges
                .iter()
                .filter_map(|e| e["label"].as_str().map(|s| s.to_string()))
                .collect();
            match remaining_choices.remove(&id) {
                Some(choice) if options.iter().any(|o| o == &choice) => {
                    selected_edges = edges
                        .into_iter()
                        .filter(|e| e["label"].as_str() == Some(choice.as_str()))
                        .collect();
                    chosen_branch = Some(choice);
                }
                _ => {
                    return Ok(json!({
                        "ok": false,
                        "engine": "rust",
                        "status": "needs_branch_choice",
                        "step_id": id,
                        "label": label,
                        "options": options
                    }));
                }
            }
        }

        let mut module_key_opt: Option<String> = None;
        if kind == "skill" {
            if let Some(mkey) = step["module"].as_str() {
                module_key_opt = Some(mkey.to_string());
                if !included_modules.contains_key(mkey) {
                    let mod_meta = &pkg.modules[mkey];
                    let entry = mod_meta["entry"].as_str().unwrap_or("");
                    let skill_body = pkg
                        .files
                        .get(entry)
                        .and_then(|p| fs::read_to_string(p).ok())
                        .unwrap_or_default();
                    let mod_root = entry.strip_suffix("SKILL.md").unwrap_or("");
                    let mut companions = Vec::new();
                    for (rel, path) in &pkg.files {
                        if rel == entry || !rel.starts_with(mod_root) {
                            continue;
                        }
                        let local = &rel[mod_root.len()..];
                        let is_text_ref = (local.starts_with("assets/")
                            || local.starts_with("references/"))
                            && [".json", ".csv", ".tsv", ".txt", ".md"]
                                .iter()
                                .any(|ext| rel.to_ascii_lowercase().ends_with(ext));
                        let mut content: Option<String> = None;
                        if is_text_ref {
                            if let Ok(bytes) = fs::read(path) {
                                if bytes.len() <= MAX_INLINE_ASSET_BYTES
                                    && bytes.len() <= remaining_inline
                                    && !bytes.contains(&0)
                                {
                                    if let Ok(txt) = String::from_utf8(bytes) {
                                        remaining_inline = remaining_inline.saturating_sub(txt.len());
                                        content = Some(txt);
                                    }
                                }
                            }
                        }
                        companions.push(json!({
                            "path": rel,
                            "inline_content": content
                        }));
                    }
                    included_modules.insert(
                        mkey.to_string(),
                        json!({
                            "key": mkey,
                            "name": mod_meta["name"].as_str().unwrap_or(""),
                            "description": mod_meta["description"].as_str().unwrap_or(""),
                            "entry": entry,
                            "skill_markdown": skill_body,
                            "companions": companions
                        }),
                    );
                }
            }
        }

        let next_ids: Vec<usize> = selected_edges
            .iter()
            .filter_map(|e| e["to"].as_u64().map(|v| v as usize))
            .collect();
        for nid in &next_ids {
            active.insert(*nid);
        }

        plan_steps.push(json!({
            "id": id,
            "type": kind,
            "label": label,
            "note": note,
            "module": module_key_opt,
            "chosen_branch": chosen_branch,
            "next_ids": next_ids
        }));
    }

    if !remaining_choices.is_empty() {
        return Err("choice supplied for inactive or nonexistent branch".to_string());
    }

    Ok(json!({
        "ok": true,
        "engine": "rust",
        "status": "ready",
        "workflow": {
            "slug": pkg.workflow["slug"].as_str().unwrap_or(""),
            "name": pkg.workflow["name"].as_str().unwrap_or(""),
            "description": pkg.workflow["description"].as_str().unwrap_or("")
        },
        "active_steps": plan_steps,
        "modules": included_modules
    }))
}

pub fn inspect_db(db_path: &Path) -> Result<Value, String> {
    let raw = fs::read_to_string(db_path)
        .map_err(|e| format!("failed to read {}: {e}", db_path.display()))?;
    let db: Value = serde_json::from_str(&raw).map_err(|e| format!("invalid json: {e}"))?;
    let skills = db["skills"]
        .as_array()
        .ok_or_else(|| "db.skills must be an array".to_string())?;
    let workflows = db["workflows"]
        .as_array()
        .ok_or_else(|| "db.workflows must be an array".to_string())?;
    let wf_summaries: Vec<Value> = workflows
        .iter()
        .map(|w| {
            json!({
                "id": w["id"].as_str().unwrap_or(""),
                "name": w["name"].as_str().unwrap_or(""),
                "desc": w["desc"].as_str().unwrap_or(""),
                "nodes_count": w["nodes"].as_array().map(|a| a.len()).unwrap_or(0),
                "edges_count": w["edges"].as_array().map(|a| a.len()).unwrap_or(0)
            })
        })
        .collect();
    Ok(json!({
        "ok": true,
        "engine": "rust",
        "skills_count": skills.len(),
        "workflows_count": workflows.len(),
        "workflows": wf_summaries
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_matches_standard_vectors() {
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
}
