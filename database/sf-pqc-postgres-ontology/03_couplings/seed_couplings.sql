SET search_path TO sf_pqc, public;

INSERT INTO sf_couplings (term_code, source_layer, target_layer, bridge_protocol, strength, failure_blast_radius) VALUES
  ('SF-TERM-CPL-01', 'Rust pqc-core', 'C c-primitives', 'C-ABI FFI', 'TIGHT'::coupling_strength, '若 FFI 契约或清零原语失效，将直接导致侧信道泄漏或全栈验签崩溃。'),
  ('SF-TERM-CPL-02', 'Java PKI / Rust Core', 'C++ cpp-hsm-engine', 'JDK FFM / C-ABI', 'TIGHT'::coupling_strength, 'HSM 会话中断将阻断根签发与批量验签吞吐，需触发备用槽位切换。'),
  ('SF-TERM-CPL-03', 'Python skillflow_auto', 'Rust pqc-py', 'PyO3 Native / ctypes', 'TIGHT'::coupling_strength, 'Python 编排层禁止自写哈希与验签，此桥断开时所有自动化任务应安全熔断。'),
  ('SF-TERM-CPL-04', 'Vue/TS/CLI Clients', 'Go go-pqtls-gateway', 'TLS 1.3 X25519MLKEM768 mTLS', 'MEDIUM'::coupling_strength, '证书过期或算法套件不匹配将在最外层直接拒连，保护内网服务免受探测。'),
  ('SF-TERM-CPL-05', 'Go go-pqtls-gateway', 'Java java-pki-migrator', 'gRPC Policy Sync', 'MEDIUM'::coupling_strength, '证书吊销列表延迟同步会产生极短窗口风险，需配合短期令牌控制暴露面。'),
  ('SF-TERM-CPL-06', 'Go go-pqtls-gateway', 'Rust skillflow-engine', 'gRPC 16MiB Frame', 'MEDIUM'::coupling_strength, '若未调大帧上限，SLH-DSA/ML-DSA 批量信封将触发传输层截断错误。'),
  ('SF-TERM-CPL-07', 'QR / Share Link', 'Go ShortLink Store', 'HTTPS Content-Addressed GET', 'LOOSE'::coupling_strength, '短链存储不可用仅影响扫码拉取，已缓存信封仍可由本地 Rust/Wasm 离线验签。'),
  ('SF-TERM-CPL-08', 'Rust pqc-wasm', 'Vue + TS Console', 'WebAssembly JS Binding', 'LOOSE'::coupling_strength, '仅暴露只读验签与临时 KEM，Wasm 沙盒崩溃不会导致任何长期私钥泄漏。'),
  ('SF-TERM-CPL-09', 'Upstream Envelope', 'Downstream Envelope', 'parent_envelope_hashes SHA3-256', 'TIGHT'::coupling_strength, '任一上游环节缺失签封都会导致下游执行门禁报 SF-POL-006 血脉断链。'),
  ('SF-TERM-CPL-10', 'Inbound Payload', 'workflow.json InputSpec', 'schema_sha3_256 Binding', 'TIGHT'::coupling_strength, '上游字段变更未同步更新 InputSpec 时，立即触发 SF-POL-005 形制失谐。')
ON CONFLICT (term_code) DO NOTHING;
