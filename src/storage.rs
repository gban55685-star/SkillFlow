use serde_json::Value;
use std::{
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

use super::{default_db, READ_LIMIT};

pub(super) struct StartupState {
    pub db: Value,
    pub notice: Option<String>,
}

pub(super) fn is_database(value: &Value) -> bool {
    value["workflows"].is_array()
        && value["skills"].is_array()
        && (value["settings"].is_object() || value["settings"].is_null())
}

enum Snapshot {
    Missing,
    Invalid,
    Valid(Value),
}

fn read_snapshot(path: &Path) -> io::Result<Snapshot> {
    let metadata = match fs::symlink_metadata(path) {
        Ok(meta) => meta,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Snapshot::Missing),
        Err(error) => return Err(error),
    };
    if !metadata.is_file() || metadata.len() > READ_LIMIT as u64 {
        return Ok(Snapshot::Invalid);
    }
    let mut bytes = Vec::new();
    File::open(path)?
        .take(READ_LIMIT as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > READ_LIMIT {
        return Ok(Snapshot::Invalid);
    }
    let value = serde_json::from_slice::<Value>(&bytes).ok();
    Ok(match value.filter(is_database) {
        Some(valid) => Snapshot::Valid(valid),
        None => Snapshot::Invalid,
    })
}

fn unique_file(path: &Path, kind: &str, extension: &str) -> io::Result<(PathBuf, File)> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis();
    let stem = path
        .file_stem()
        .and_then(|value| value.to_str())
        .unwrap_or("data");
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    for attempt in 0..64 {
        let side = path.with_file_name(format!(
            "{stem}.{kind}-{millis}-{}-{attempt}.{extension}",
            std::process::id()
        ));
        match options.open(&side) {
            Ok(file) => return Ok((side, file)),
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => continue,
            Err(error) => return Err(error),
        }
    }
    Err(io::Error::new(
        io::ErrorKind::AlreadyExists,
        "无法创建独立恢复文件。",
    ))
}

fn preserve_original(path: &Path) -> io::Result<PathBuf> {
    let meta = fs::symlink_metadata(path)?;
    if !meta.is_file() || meta.len() > READ_LIMIT as u64 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "主文件不是普通文件或超过大小限制，未自动替换。请先手动备份。",
        ));
    }
    let mut source = File::open(path)?.take(READ_LIMIT as u64 + 1);
    let (archive, mut output) = unique_file(path, "corrupt", "json")?;
    let result = (|| {
        if io::copy(&mut source, &mut output)? > READ_LIMIT as u64 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "主文件超过备份大小限制。",
            ));
        }
        output.sync_all()
    })();
    drop(output);
    if let Err(error) = result {
        let _ = fs::remove_file(&archive);
        return Err(error);
    }
    Ok(archive)
}

fn restore_primary(path: &Path, db: &Value) -> io::Result<()> {
    let (tmp, mut output) = unique_file(path, "restore", "tmp")?;
    let written = (|| -> io::Result<()> {
        serde_json::to_writer(&mut output, db)?;
        output.flush()?;
        output.sync_all()
    })();
    drop(output);
    if let Err(error) = written.and_then(|()| fs::rename(&tmp, path)) {
        let _ = fs::remove_file(&tmp);
        return Err(error);
    }
    Ok(())
}

pub(super) fn load(path: &Path) -> io::Result<StartupState> {
    let source = read_snapshot(path)?;
    if let Snapshot::Valid(db) = source {
        return Ok(StartupState { db, notice: None });
    }
    match read_snapshot(&path.with_extension("bak"))? {
        Snapshot::Missing if matches!(source, Snapshot::Missing) => {
            Ok(StartupState { db: default_db(), notice: None })
        }
        Snapshot::Valid(db) => {
            let notice = if matches!(source, Snapshot::Invalid) {
                let archive = preserve_original(path)?;
                format!(
                    "已从本地备份恢复技能库。损坏的原文件已保留为 {}，未删除。",
                    archive.file_name().unwrap_or_default().to_string_lossy()
                )
            } else {
                "主数据文件缺失，已从本地备份恢复技能库。".to_owned()
            };
            restore_primary(path, &db)?;
            Ok(StartupState { db, notice: Some(notice) })
        }
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "主数据文件不可读取，且没有可用备份。请先复制数据目录，再检查 data.json 和 data.bak。本次未覆盖文件。",
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::sync::atomic::{AtomicUsize, Ordering};

    struct TestDir(PathBuf);
    impl TestDir {
        fn new() -> Self {
            static COUNTER: AtomicUsize = AtomicUsize::new(0);
            for _ in 0..64 {
                let path = std::env::temp_dir().join(format!(
                    "skillflow-storage-test-{}-{}",
                    std::process::id(),
                    COUNTER.fetch_add(1, Ordering::Relaxed)
                ));
                if fs::create_dir(&path).is_ok() {
                    return Self(path);
                }
            }
            panic!("could not create isolated test directory");
        }
        fn main(&self) -> PathBuf {
            self.0.join("data.json")
        }
    }
    impl Drop for TestDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }
    fn fixture(label: &str) -> Value {
        json!({"skills":[],"workflows":[{"name":label}],"settings":{"lan":false}})
    }

    #[test]
    fn fresh_profile_starts_empty_without_writing_a_file() {
        let d = TestDir::new();
        let state = load(&d.main()).unwrap();
        assert_eq!(state.db, default_db());
        assert!(state.notice.is_none());
        assert!(!d.main().exists());
    }

    #[test]
    fn valid_primary_is_not_replaced_with_an_older_backup() {
        let d = TestDir::new();
        fs::write(d.main(), fixture("current").to_string()).unwrap();
        fs::write(d.main().with_extension("bak"), fixture("old").to_string()).unwrap();
        let state = load(&d.main()).unwrap();
        assert_eq!(state.db, fixture("current"));
        assert!(state.notice.is_none());
    }

    #[test]
    fn corrupt_primary_is_preserved_and_backup_recovers() {
        let d = TestDir::new();
        let primary = d.main();
        let bytes = fixture("kept").to_string();
        fs::write(&primary, b"partial data {").unwrap();
        fs::write(primary.with_extension("bak"), &bytes).unwrap();
        let state = load(&primary).unwrap();
        assert_eq!(state.db, fixture("kept"));
        assert!(state.notice.unwrap().contains("已从本地备份恢复"));
        assert_eq!(fs::read_to_string(&primary).unwrap(), bytes);
        assert_eq!(
            fs::read_to_string(primary.with_extension("bak")).unwrap(),
            bytes
        );
        let archives: Vec<_> = fs::read_dir(&d.0)
            .unwrap()
            .map(|p| p.unwrap().path())
            .filter(|p| {
                p.file_name()
                    .unwrap()
                    .to_string_lossy()
                    .starts_with("data.corrupt-")
            })
            .collect();
        assert_eq!(archives.len(), 1);
        assert_eq!(fs::read(&archives[0]).unwrap(), b"partial data {");
        assert!(load(&primary).unwrap().notice.is_none());
    }

    #[test]
    fn missing_primary_uses_a_valid_backup() {
        let d = TestDir::new();
        let primary = d.main();
        fs::write(
            primary.with_extension("bak"),
            fixture("recovered").to_string(),
        )
        .unwrap();
        let state = load(&primary).unwrap();
        assert_eq!(state.db, fixture("recovered"));
        assert!(state.notice.unwrap().contains("主数据文件缺失"));
        assert!(primary.exists());
    }

    #[test]
    fn both_invalid_are_untouched() {
        let d = TestDir::new();
        let primary = d.main();
        let backup = primary.with_extension("bak");
        fs::write(&primary, b"partial").unwrap();
        fs::write(&backup, b"[]").unwrap();
        match load(&primary) {
            Err(error) => assert_eq!(error.kind(), io::ErrorKind::InvalidData),
            Ok(_) => panic!("corrupt profile silently opened"),
        }
        assert_eq!(fs::read(&primary).unwrap(), b"partial");
        assert_eq!(fs::read(&backup).unwrap(), b"[]");
    }

    #[test]
    fn non_regular_primary_is_not_overwritten_even_with_good_backup() {
        let d = TestDir::new();
        let primary = d.main();
        fs::create_dir(&primary).unwrap();
        fs::write(primary.with_extension("bak"), fixture("old").to_string()).unwrap();
        assert!(load(&primary).is_err());
        assert!(primary.is_dir());
    }
}
