"""Dual-mode bridge between Python workflow automation and Rust data processing.

Supports three modes (`bridge="auto" | "pyo3" | "cli"`):
1. `pyo3`: Native Python extension (`skillflow_rust_ext` built with PyO3 + maturin), zero process overhead.
2. `cli`:  Subprocess IPC calling compiled `skillflow-engine` binary with JSON stdout.
3. Fallback: Schema-identical pure-Python backend when Rust is not yet compiled (unless `require_rust=True`).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

MAX_FILES = 512
MAX_SINGLE_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_INLINE_ASSET_BYTES = 16 * 1024
MAX_TOTAL_INLINE_BYTES = 128 * 1024

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


class EngineError(RuntimeError):
    """Raised when data validation, cleaning, or Rust engine execution fails."""


def _try_import_pyo3() -> Optional[Any]:
    try:
        import skillflow_rust_ext  # type: ignore
        return skillflow_rust_ext
    except ImportError:
        return None


def find_rust_engine(project_root: Optional[Path] = None) -> Optional[Path]:
    """Locate the compiled `skillflow-engine` binary if available."""
    env_bin = os.environ.get("SKILLFLOW_ENGINE_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return p

    exe_name = "skillflow-engine.exe" if os.name == "nt" else "skillflow-engine"
    candidates: List[Path] = []
    if project_root is not None:
        candidates.extend(
            [
                project_root / "bin" / exe_name,
                project_root / "target" / "release" / exe_name,
                project_root / "target" / "debug" / exe_name,
            ]
        )
    here = Path(__file__).resolve()
    # Handle PyInstaller frozen bundle (_MEIPASS) as well as source layout
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "bin" / exe_name)
    if len(here.parents) >= 3:
        repo_guess = here.parents[2]
        candidates.extend(
            [
                repo_guess / "bin" / exe_name,
                repo_guess / "target" / "release" / exe_name,
                repo_guess / "target" / "debug" / exe_name,
            ]
        )
    for cand in candidates:
        if cand.is_file():
            return cand
    found = shutil.which(exe_name)
    return Path(found) if found else None


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Safely extract a SkillFlow ZIP package, blocking path traversal and symlinks."""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_FILES + 64:
            raise EngineError("zip contains too many entries")
        total_uncompressed = 0
        for info in infos:
            unix_mode = info.external_attr >> 16
            if stat.S_ISLNK(unix_mode):
                raise EngineError(f"unexpected symbolic link in zip: {info.filename}")
            if info.file_size > MAX_SINGLE_FILE_BYTES:
                raise EngineError(f"zip entry exceeds single-file limit: {info.filename}")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_TOTAL_BYTES:
                raise EngineError("zip exceeds total uncompressed size limit")
            target = (dest_resolved / info.filename).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise EngineError(f"zip path traversal blocked: {info.filename}")
        zf.extractall(dest_resolved)

    children = [p for p in dest_resolved.iterdir() if p.name != "__MACOSX"]
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return dest_resolved


@contextmanager
def open_package_dir(package_path: Path) -> Iterator[Path]:
    """Yield a package root directory, extracting `.zip` into a temp dir if needed."""
    package_path = Path(package_path)
    if package_path.is_dir():
        yield package_path
        return
    if package_path.is_file() and package_path.suffix.lower() == ".zip":
        with tempfile.TemporaryDirectory(prefix="skillflow_pkg_") as tmp:
            yield safe_extract_zip(package_path, Path(tmp))
        return
    raise EngineError(f"package path must be a directory or .zip file: {package_path}")


class RustDataEngine:
    """Data-processing facade supporting PyO3 native ext, CLI JSON IPC, and Python fallback."""

    def __init__(
        self,
        bridge: str = "auto",
        binary_path: Optional[Path] = None,
        require_rust: bool = False,
    ) -> None:
        if bridge not in ("auto", "pyo3", "cli"):
            raise ValueError(f"unsupported bridge mode: {bridge}")
        self.requested_bridge = bridge
        self.pyo3_mod = _try_import_pyo3() if bridge in ("auto", "pyo3") else None
        self.binary_path = (binary_path or find_rust_engine()) if bridge in ("auto", "cli") else None

        if bridge == "pyo3" and self.pyo3_mod is None:
            raise EngineError(
                "PyO3 native extension `skillflow_rust_ext` is not installed. "
                "Build it via `maturin develop --release -m rust_pyext/Cargo.toml`."
            )
        if bridge == "cli" and self.binary_path is None:
            raise EngineError(
                "Rust CLI binary `skillflow-engine` not found. Build it with `cargo build --release --locked`."
            )
        if require_rust and self.pyo3_mod is None and self.binary_path is None:
            raise EngineError(
                "No Rust backend available (neither PyO3 `skillflow_rust_ext` nor CLI `skillflow-engine`)."
            )

    @property
    def backend_name(self) -> str:
        if self.pyo3_mod is not None:
            return "rust-pyo3"
        if self.binary_path is not None:
            return "rust-cli"
        return "python-fallback"

    def _run_rust_cli(self, args: List[str]) -> Dict[str, Any]:
        assert self.binary_path is not None
        proc = subprocess.run(
            [str(self.binary_path), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        stdout = proc.stdout.strip()
        if not stdout:
            raise EngineError(f"rust engine returned empty output (code={proc.returncode}): {proc.stderr.strip()}")
        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise EngineError(f"rust engine returned invalid JSON: {exc}") from exc
        if proc.returncode == 1 or (not payload.get("ok") and payload.get("status") != "needs_branch_choice"):
            raise EngineError(payload.get("error", f"rust engine error (code={proc.returncode})"))
        payload["engine"] = "rust-cli"
        return payload

    def validate_package_dir(self, pkg_dir: Path) -> Dict[str, Any]:
        if self.pyo3_mod is not None:
            try:
                return json.loads(self.pyo3_mod.validate_package_json(str(pkg_dir)))
            except ValueError as exc:
                raise EngineError(str(exc)) from exc
        if self.binary_path is not None:
            return self._run_rust_cli(["validate-package", str(pkg_dir)])
        return _py_validate_package(pkg_dir)

    def validate_package(self, package_path: Path) -> Dict[str, Any]:
        with open_package_dir(package_path) as pkg_dir:
            return self.validate_package_dir(pkg_dir)

    def plan_package_dir(self, pkg_dir: Path, choices: Optional[Dict[int, str]] = None) -> Dict[str, Any]:
        choices = choices or {}
        if self.pyo3_mod is not None:
            try:
                str_choices = {str(k): v for k, v in choices.items()}
                return json.loads(self.pyo3_mod.plan_package_json(str(pkg_dir), json.dumps(str_choices)))
            except ValueError as exc:
                raise EngineError(str(exc)) from exc
        if self.binary_path is not None:
            args = ["plan-package", str(pkg_dir)]
            for step_id, label in sorted(choices.items()):
                args.extend(["--choose", f"{step_id}={label}"])
            return self._run_rust_cli(args)
        return _py_plan_package(pkg_dir, choices)

    def plan_package(self, package_path: Path, choices: Optional[Dict[int, str]] = None) -> Dict[str, Any]:
        with open_package_dir(package_path) as pkg_dir:
            return self.plan_package_dir(pkg_dir, choices=choices)

    def clean_file(
        self,
        file_path: Path,
        data_type: str = "auto",
        min_level: str = "DEBUG",
        redact_pii: bool = False,
        dedup: bool = True,
        max_chars: int = 4000,
    ) -> Dict[str, Any]:
        file_path = Path(file_path)
        options = {
            "data_type": data_type,
            "min_level": min_level,
            "redact_pii": redact_pii,
            "dedup": dedup,
            "max_chars": max_chars,
        }
        if self.pyo3_mod is not None:
            try:
                return json.loads(self.pyo3_mod.clean_file_json(str(file_path), json.dumps(options)))
            except ValueError as exc:
                raise EngineError(str(exc)) from exc
        if self.binary_path is not None:
            args = ["clean-file", str(file_path), "--type", data_type, "--min-level", min_level, "--max-chars", str(max_chars)]
            if redact_pii:
                args.append("--redact-pii")
            if not dedup:
                args.append("--no-dedup")
            return self._run_rust_cli(args)
        return _py_clean_file(file_path, options)

    def inspect_db(self, db_path: Path) -> Dict[str, Any]:
        if self.pyo3_mod is not None:
            try:
                return json.loads(self.pyo3_mod.inspect_db_json(str(db_path)))
            except ValueError as exc:
                raise EngineError(str(exc)) from exc
        if self.binary_path is not None:
            return self._run_rust_cli(["inspect-db", str(db_path)])
        return _py_inspect_db(db_path)


# ───────── Pure-Python Fallback (schema-identical to Rust engine & cleaner) ─────────


def _redact_pii(text: str) -> str:
    tokens = []
    for tok in text.split(" "):
        if "@" in tok and "." in tok.split("@", 1)[1] and not tok.startswith("@"):
            tokens.append("[REDACTED_EMAIL]")
        else:
            digits = sum(1 for c in tok if c.isdigit())
            if digits >= 11 and digits * 2 >= len(tok):
                tokens.append("[REDACTED_NUMBER]")
            else:
                tokens.append(tok)
    return " ".join(tokens)


def _py_clean_csv(raw: str, opts: Dict[str, Any]) -> Dict[str, Any]:
    norm = raw.lstrip("\ufeff").replace("\r\n", "\n")
    lines = norm.splitlines()
    if not lines:
        return {
            "ok": True,
            "engine": "python-fallback",
            "data_type": "csv",
            "stats": {"raw_rows": 0, "valid_rows": 0, "duplicates_removed": 0, "malformed_rows": 0, "columns": []},
            "cleaned_text": "",
            "preview_rows": [],
        }
    delim = "\t" if ("\t" in lines[0] and "," not in lines[0]) else ","
    reader = csv.reader(io.StringIO(norm), delimiter=delim)
    rows = list(reader)
    headers = [c.strip() for c in rows[0]]
    col_count = len(headers)

    out_buf = io.StringIO()
    writer = csv.writer(out_buf, lineterminator="\n")
    writer.writerow(headers)

    seen = set()
    preview_rows: List[List[str]] = []
    raw_rows = valid_rows = duplicates_removed = malformed_rows = 0
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        raw_rows += 1
        fields = [c.strip() for c in row]
        if len(fields) != col_count:
            malformed_rows += 1
            continue
        if opts.get("redact_pii"):
            fields = [_redact_pii(f) for f in fields]
        key = tuple(fields)
        if opts.get("dedup", True) and key in seen:
            duplicates_removed += 1
            continue
        seen.add(key)
        valid_rows += 1
        if len(preview_rows) < 5:
            preview_rows.append(fields)
        writer.writerow(fields)

    return {
        "ok": True,
        "engine": "python-fallback",
        "data_type": "csv",
        "stats": {
            "raw_rows": raw_rows,
            "valid_rows": valid_rows,
            "duplicates_removed": duplicates_removed,
            "malformed_rows": malformed_rows,
            "columns": headers,
        },
        "cleaned_text": out_buf.getvalue().rstrip("\n"),
        "preview_rows": preview_rows,
    }


def _level_rank(lvl: str) -> int:
    lvl = lvl.upper()
    if lvl in ("ERROR", "FATAL", "CRITICAL"):
        return 4
    if lvl in ("WARN", "WARNING"):
        return 3
    if lvl == "INFO":
        return 2
    return 1


def _detect_level(line: str) -> str:
    up = line.upper()
    if any(k in up for k in ("FATAL", "CRITICAL", "ERROR")):
        return "ERROR"
    if "WARN" in up:
        return "WARN"
    if "INFO" in up:
        return "INFO"
    return "DEBUG"


def _py_clean_log(raw: str, opts: Dict[str, Any]) -> Dict[str, Any]:
    norm = raw.lstrip("\ufeff").replace("\r\n", "\n")
    min_level = str(opts.get("min_level", "DEBUG")).upper()
    min_rank = _level_rank(min_level)
    counts = {"ERROR": 0, "WARN": 0, "INFO": 0, "DEBUG": 0}
    raw_lines = kept_lines = collapsed = 0
    out_lines: List[str] = []
    last: Optional[str] = None
    rep = 0

    def flush() -> None:
        nonlocal last, rep
        if last is not None:
            out_lines.append(f"{last}  [x{rep}]" if rep > 1 else last)
            last = None
            rep = 0

    for line in norm.splitlines():
        s = _ANSI_RE.sub("", line).strip()
        if not s:
            continue
        raw_lines += 1
        lvl = _detect_level(s)
        counts[lvl] += 1
        if _level_rank(lvl) < min_rank:
            continue
        if opts.get("redact_pii"):
            s = _redact_pii(s)
        if opts.get("dedup", True) and s == last:
            rep += 1
            collapsed += 1
        else:
            flush()
            last = s
            rep = 1
            kept_lines += 1
    flush()

    return {
        "ok": True,
        "engine": "python-fallback",
        "data_type": "log",
        "stats": {
            "raw_lines": raw_lines,
            "kept_lines": kept_lines,
            "collapsed_duplicates": collapsed,
            "levels": counts,
            "min_level": min_level,
        },
        "cleaned_text": "\n".join(out_lines),
    }


def _py_clean_doc(raw: str, opts: Dict[str, Any]) -> Dict[str, Any]:
    norm = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\u3000", " ")
    no_html = _HTML_TAG_RE.sub("", norm)
    paragraphs: List[str] = []
    cur: List[str] = []
    seen = set()
    dups = 0

    def commit() -> None:
        nonlocal dups
        if not cur:
            return
        para = "\n".join(cur)
        cur.clear()
        if opts.get("redact_pii"):
            para = _redact_pii(para)
        if opts.get("dedup", True) and para in seen:
            dups += 1
            return
        seen.add(para)
        paragraphs.append(para)

    for line in no_html.splitlines():
        t = line.strip()
        if not t:
            commit()
        else:
            cur.append(t)
    commit()

    cleaned_text = "\n\n".join(paragraphs)
    max_chars = max(200, int(opts.get("max_chars", 4000)))
    chunks: List[str] = []
    buf = ""
    for p in paragraphs:
        if buf and len(buf) + len(p) + 2 > max_chars:
            chunks.append(buf)
            buf = ""
        buf = f"{buf}\n\n{p}" if buf else p
    if buf:
        chunks.append(buf)

    return {
        "ok": True,
        "engine": "python-fallback",
        "data_type": "doc",
        "stats": {
            "raw_chars": len(raw),
            "cleaned_chars": len(cleaned_text),
            "paragraphs": len(paragraphs),
            "duplicates_removed": dups,
            "chunks_count": len(chunks),
        },
        "cleaned_text": cleaned_text,
        "chunks": chunks,
    }


def _py_clean_file(path: Path, opts: Dict[str, Any]) -> Dict[str, Any]:
    if not path.is_file():
        raise EngineError(f"input file not found: {path}")
    raw = path.read_text(encoding="utf-8-sig")
    dtype = str(opts.get("data_type", "auto")).lower()
    if dtype == "auto":
        ext = path.suffix.lower().lstrip(".")
        if ext in ("csv", "tsv"):
            dtype = "csv"
        elif ext == "log":
            dtype = "log"
        else:
            dtype = "doc"
    if dtype in ("csv", "tsv"):
        res = _py_clean_csv(raw, opts)
    elif dtype == "log":
        res = _py_clean_log(raw, opts)
    else:
        res = _py_clean_doc(raw, opts)
    res["source_path"] = str(path)
    return res


def _py_verify_internal(root: Path) -> Dict[str, Any]:
    if not root.is_dir():
        raise EngineError(f"package directory not found: {root}")
    paths: Dict[str, Path] = {}
    for entry in root.rglob("*"):
        if entry.is_symlink():
            raise EngineError(f"unexpected symbolic link: {entry}")
        if not entry.is_dir():
            if not entry.is_file():
                raise EngineError(f"unexpected filesystem entry: {entry}")
            paths[entry.relative_to(root).as_posix()] = entry

    if "manifest.json" not in paths:
        raise EngineError("missing manifest.json")
    manifest = json.loads(paths.pop("manifest.json").read_text("utf-8"))
    if manifest.get("format") != "skillflow-manifest/v1":
        raise EngineError("unsupported manifest format")
    records = manifest.get("files")
    if not isinstance(records, list) or len(records) > MAX_FILES or len(records) != len(paths):
        raise EngineError("missing, unexpected, or too many files in manifest")
    seen = set()
    total_bytes = 0
    for rec in records:
        rel = rec.get("path")
        expected_bytes = rec.get("bytes")
        expected_sha = rec.get("sha256")
        if not isinstance(rel, str) or rel in seen or rel not in paths:
            raise EngineError(f"missing or duplicate manifest path: {rel}")
        seen.add(rel)
        data = paths[rel].read_bytes()
        actual_bytes = len(data)
        total_bytes += actual_bytes
        if actual_bytes != expected_bytes or actual_bytes > MAX_SINGLE_FILE_BYTES or total_bytes > MAX_TOTAL_BYTES:
            raise EngineError(f"size mismatch or limit exceeded: {rel}")
        actual_sha = hashlib.sha256(data).hexdigest()
        if actual_sha != expected_sha:
            raise EngineError(f"sha256 checksum mismatch for {rel}: expected {expected_sha}, got {actual_sha}")

    if "SKILL.md" not in paths or "PROMPT.txt" not in paths or "workflow.json" not in paths:
        raise EngineError("package missing required SKILL.md, PROMPT.txt, or workflow.json")
    workflow = json.loads(paths["workflow.json"].read_text("utf-8"))
    if workflow.get("format") != "skillflow/v2":
        raise EngineError("unsupported workflow.json format (expected skillflow/v2)")

    modules_list = workflow.get("modules")
    if not isinstance(modules_list, list) or not modules_list:
        raise EngineError("workflow.modules cannot be empty")
    modules: Dict[str, Dict[str, Any]] = {}
    for m in modules_list:
        key = m.get("key")
        entry = m.get("entry")
        if not isinstance(key, str) or key in modules or entry != f"references/modules/{key}/SKILL.md" or entry not in paths:
            raise EngineError(f"broken module reference: {key} -> {entry}")
        modules[key] = m

    steps = workflow.get("steps")
    if not isinstance(steps, list) or not (1 < len(steps) <= 200):
        raise EngineError("bad workflow step count")

    reachable = {1}
    for idx, step in enumerate(steps, 1):
        kind = step.get("type")
        if (
            step.get("id") != idx
            or idx not in reachable
            or (kind == "start") != (idx == 1)
            or kind not in ("start", "skill", "branch", "end")
        ):
            raise EngineError(f"bad step or unreachable node at step {idx}")
        if kind == "skill" and step.get("module") not in modules:
            raise EngineError(f"step {idx} references unknown module")
        nxt = step.get("next")
        if not isinstance(nxt, list):
            raise EngineError(f"step {idx} missing next array")
        targets = [e.get("to") for e in nxt]
        if len(set(targets)) != len(targets) or not all(isinstance(t, int) and idx < t <= len(steps) for t in targets):
            raise EngineError(f"bad edge (cycle, backward, out-of-range, or duplicate) at step {idx}")
        if kind == "end" and targets:
            raise EngineError(f"end step {idx} must not have outgoing edges")
        if kind == "branch":
            labels = {str(e.get("label", "")).strip().casefold() for e in nxt}
            if not str(step.get("label", "")).strip() or len(labels) != len(targets) or len(targets) < 2 or "" in labels:
                raise EngineError(f"invalid branch step {idx}")
        reachable.update(targets)

    return {"workflow": workflow, "modules": modules, "paths": paths, "total_bytes": total_bytes}


def _py_validate_package(root: Path) -> Dict[str, Any]:
    pkg = _py_verify_internal(root)
    wf = pkg["workflow"]
    return {
        "ok": True,
        "engine": "python-fallback",
        "files_count": len(pkg["paths"]),
        "total_bytes": pkg["total_bytes"],
        "modules_count": len(pkg["modules"]),
        "steps_count": len(wf["steps"]),
        "workflow_name": wf.get("name", ""),
        "slug": wf.get("slug", ""),
        "description": wf.get("description", ""),
    }


def _py_plan_package(root: Path, choices: Dict[int, str]) -> Dict[str, Any]:
    pkg = _py_verify_internal(root)
    wf = pkg["workflow"]
    modules = pkg["modules"]
    paths = pkg["paths"]

    remaining_choices = dict(choices)
    active = {1}
    plan_steps: List[Dict[str, Any]] = []
    included_modules: Dict[str, Dict[str, Any]] = {}
    remaining_inline = MAX_TOTAL_INLINE_BYTES

    for step in wf["steps"]:
        sid = step["id"]
        if sid not in active:
            continue
        kind = step["type"]
        edges = list(step["next"])
        chosen_branch: Optional[str] = None

        if kind == "branch":
            options = [e["label"] for e in edges]
            choice = remaining_choices.pop(sid, None)
            if choice not in options:
                return {
                    "ok": False,
                    "engine": "python-fallback",
                    "status": "needs_branch_choice",
                    "step_id": sid,
                    "label": step.get("label", ""),
                    "options": options,
                }
            edges = [e for e in edges if e["label"] == choice]
            chosen_branch = choice

        mod_key = step.get("module") if kind == "skill" else None
        if mod_key and mod_key not in included_modules:
            mod_meta = modules[mod_key]
            entry = mod_meta["entry"]
            skill_md = paths[entry].read_text("utf-8-sig")
            mod_root = entry[: -len("SKILL.md")]
            companions = []
            for rel, fpath in sorted(paths.items()):
                if rel == entry or not rel.startswith(mod_root):
                    continue
                local = rel[len(mod_root) :]
                inline_content = None
                if local.startswith(("assets/", "references/")) and fpath.suffix.lower() in (
                    ".json",
                    ".csv",
                    ".tsv",
                    ".txt",
                    ".md",
                ):
                    raw = fpath.read_bytes()
                    if len(raw) <= min(MAX_INLINE_ASSET_BYTES, remaining_inline) and b"\x00" not in raw:
                        try:
                            inline_content = raw.decode("utf-8-sig")
                            remaining_inline -= len(inline_content.encode("utf-8"))
                        except UnicodeDecodeError:
                            inline_content = None
                companions.append({"path": rel, "inline_content": inline_content})
            included_modules[mod_key] = {
                "key": mod_key,
                "name": mod_meta.get("name", ""),
                "description": mod_meta.get("description", ""),
                "entry": entry,
                "skill_markdown": skill_md,
                "companions": companions,
            }

        next_ids = [e["to"] for e in edges]
        active.update(next_ids)
        plan_steps.append(
            {
                "id": sid,
                "type": kind,
                "label": step.get("label", ""),
                "note": step.get("note", ""),
                "module": mod_key,
                "chosen_branch": chosen_branch,
                "next_ids": next_ids,
            }
        )

    if remaining_choices:
        raise EngineError("choice supplied for inactive or nonexistent branch")

    return {
        "ok": True,
        "engine": "python-fallback",
        "status": "ready",
        "workflow": {
            "slug": wf.get("slug", ""),
            "name": wf.get("name", ""),
            "description": wf.get("description", ""),
        },
        "active_steps": plan_steps,
        "modules": included_modules,
    }


def _py_inspect_db(db_path: Path) -> Dict[str, Any]:
    db = json.loads(Path(db_path).read_text("utf-8"))
    skills = db.get("skills")
    workflows = db.get("workflows")
    if not isinstance(skills, list) or not isinstance(workflows, list):
        raise EngineError("invalid data.json: skills and workflows must be arrays")
    return {
        "ok": True,
        "engine": "python-fallback",
        "skills_count": len(skills),
        "workflows_count": len(workflows),
        "workflows": [
            {
                "id": w.get("id", ""),
                "name": w.get("name", ""),
                "desc": w.get("desc", ""),
                "nodes_count": len(w.get("nodes", [])),
                "edges_count": len(w.get("edges", [])),
            }
            for w in workflows
        ],
    }
