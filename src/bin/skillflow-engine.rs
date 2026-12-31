//! SkillFlow Rust 数据处理命令行工具（供 Python 工作流自动化层通过 JSON IPC 调用）。

use serde_json::json;
use skillflow::{
    data_cleaner::{clean_file, CleanOptions},
    data_engine::{inspect_db, plan_package, sha256_hex, validate_package},
};
use std::{collections::HashMap, env, fs, path::Path, process::ExitCode};

fn print_usage() {
    eprintln!(
        "Usage:\n  \
         skillflow-engine validate-package <dir>\n  \
         skillflow-engine plan-package <dir> [--choose STEP=LABEL ...]\n  \
         skillflow-engine clean-file <path> [--type auto|csv|log|doc] [--min-level DEBUG|INFO|WARN|ERROR] [--redact-pii] [--no-dedup] [--max-chars N]\n  \
         skillflow-engine inspect-db <data.json>\n  \
         skillflow-engine sha256 <file>"
    );
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        print_usage();
        return ExitCode::from(1);
    }

    match args[0].as_str() {
        "validate-package" => {
            let Some(dir) = args.get(1) else {
                print_usage();
                return ExitCode::from(1);
            };
            match validate_package(Path::new(dir)) {
                Ok(v) => {
                    println!("{v}");
                    ExitCode::SUCCESS
                }
                Err(err) => {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": err}));
                    ExitCode::from(1)
                }
            }
        }
        "plan-package" => {
            let Some(dir) = args.get(1) else {
                print_usage();
                return ExitCode::from(1);
            };
            let mut choices: HashMap<usize, String> = HashMap::new();
            let mut i = 2;
            while i < args.len() {
                if args[i] == "--choose" {
                    let Some(pair) = args.get(i + 1) else {
                        println!("{}", json!({"ok": false, "engine": "rust", "error": "missing value for --choose"}));
                        return ExitCode::from(1);
                    };
                    let Some((k, v)) = pair.split_once('=') else {
                        println!("{}", json!({"ok": false, "engine": "rust", "error": "invalid --choose format, expected STEP=LABEL"}));
                        return ExitCode::from(1);
                    };
                    let Ok(step_id) = k.parse::<usize>() else {
                        println!("{}", json!({"ok": false, "engine": "rust", "error": "invalid step id in --choose"}));
                        return ExitCode::from(1);
                    };
                    if choices.insert(step_id, v.to_string()).is_some() {
                        println!("{}", json!({"ok": false, "engine": "rust", "error": "duplicate branch choice"}));
                        return ExitCode::from(1);
                    }
                    i += 2;
                } else {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": format!("unknown argument: {}", args[i])}));
                    return ExitCode::from(1);
                }
            }
            match plan_package(Path::new(dir), &choices) {
                Ok(v) => {
                    let needs_choice = v["status"].as_str() == Some("needs_branch_choice");
                    println!("{v}");
                    if needs_choice { ExitCode::from(2) } else { ExitCode::SUCCESS }
                }
                Err(err) => {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": err}));
                    ExitCode::from(1)
                }
            }
        }
        "clean-file" => {
            let Some(file) = args.get(1) else {
                print_usage();
                return ExitCode::from(1);
            };
            let mut opts = CleanOptions::default();
            let mut i = 2;
            while i < args.len() {
                match args[i].as_str() {
                    "--type" => {
                        if let Some(v) = args.get(i + 1) {
                            opts.data_type = v.to_ascii_lowercase();
                            i += 2;
                        } else {
                            return ExitCode::from(1);
                        }
                    }
                    "--min-level" => {
                        if let Some(v) = args.get(i + 1) {
                            opts.min_level = v.to_ascii_uppercase();
                            i += 2;
                        } else {
                            return ExitCode::from(1);
                        }
                    }
                    "--redact-pii" => {
                        opts.redact_pii = true;
                        i += 1;
                    }
                    "--no-dedup" => {
                        opts.dedup = false;
                        i += 1;
                    }
                    "--max-chars" => {
                        if let Some(v) = args.get(i + 1).and_then(|s| s.parse::<usize>().ok()) {
                            opts.max_chars = v;
                            i += 2;
                        } else {
                            return ExitCode::from(1);
                        }
                    }
                    other => {
                        println!("{}", json!({"ok": false, "engine": "rust", "error": format!("unknown flag: {other}")}));
                        return ExitCode::from(1);
                    }
                }
            }
            match clean_file(Path::new(file), &opts) {
                Ok(v) => {
                    println!("{v}");
                    ExitCode::SUCCESS
                }
                Err(err) => {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": err}));
                    ExitCode::from(1)
                }
            }
        }
        "inspect-db" => {
            let Some(file) = args.get(1) else {
                print_usage();
                return ExitCode::from(1);
            };
            match inspect_db(Path::new(file)) {
                Ok(v) => {
                    println!("{v}");
                    ExitCode::SUCCESS
                }
                Err(err) => {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": err}));
                    ExitCode::from(1)
                }
            }
        }
        "sha256" => {
            let Some(file) = args.get(1) else {
                print_usage();
                return ExitCode::from(1);
            };
            match fs::read(file) {
                Ok(bytes) => {
                    println!(
                        "{}",
                        json!({"ok": true, "engine": "rust", "path": file, "bytes": bytes.len(), "sha256": sha256_hex(&bytes)})
                    );
                    ExitCode::SUCCESS
                }
                Err(e) => {
                    println!("{}", json!({"ok": false, "engine": "rust", "error": format!("failed to read {file}: {e}")}));
                    ExitCode::from(1)
                }
            }
        }
        _ => {
            print_usage();
            ExitCode::from(1)
        }
    }
}
