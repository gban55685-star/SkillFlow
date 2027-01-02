SET search_path TO sf_pqc, public;

INSERT INTO sf_policy_errors (policy_code, term_code, severity, spoken_title, spoken_reason, trace_origin, remediation) VALUES
  ('SF-POL-001', 'SF-TERM-ERR-01', 'CRITICAL'::severity_level, '【密码降级拦截】', '算法或 OID 不在允许的后量子/混合清单内，禁止降级放行', 'C/Rust 单一密码内核 → 信封头算法校验', '请切换为 Ed25519+ML-DSA-65 或 SLH-DSA-SHA2-128s 后重新签发'),
  ('SF-POL-002', 'SF-TERM-ERR-02', 'HIGH'::severity_level, '【身份凭证过期】', '调用方身份令牌已超过有效期，已按超时拦截', 'Go 鉴权网关 / Rust 验签核 → 有效期校验', '请向 Java PKI 重新申请短期混合证书或刷新会话令牌'),
  ('SF-POL-003', 'SF-TERM-ERR-03', 'HIGH'::severity_level, '【越权操作拦截】', '当前身份未获批该操作权限，禁止跨权调用', 'Go 网关 / Java PKI / Python 门禁 → Scope 权限校验', '请联系管理员在 Java PKI 策略台补授对应 Scope 权限'),
  ('SF-POL-004', 'SF-TERM-ERR-04', 'HIGH'::severity_level, '【重放攻击拦截】', '检测到重复使用的防重放 Nonce，疑似旧请求回放', 'Go 鉴权网关 / Python 入站门禁 → Nonce 滑窗去重', '请重新生成 16 字节随机 Nonce 并重新签名提交'),
  ('SF-POL-005', 'SF-TERM-ERR-05', 'MEDIUM'::severity_level, '【输入契约不对齐】', '提交数据的 Schema 标识或摘要与目标工作流声明不一致', 'Rust 验签核 → Schema 契约对齐校验', '请核对工作流 InputSpec 并按统一规范化配置重新对齐'),
  ('SF-POL-006', 'SF-TERM-ERR-06', 'HIGH'::severity_level, '【血缘父链断裂】', '当前输入缺少合法的上游父信封哈希，无法溯源可信来源', 'Python 编排层 / Rust 验签核 → 父哈希链校验', '请先完成上游输入的入站签封并将父哈希写入信封'),
  ('SF-POL-007', 'SF-TERM-ERR-07', 'CRITICAL'::severity_level, '【内容或脚本篡改拦截】', '规范化摘要与签名信封不符，数据文件或 scripts/ 已被改动', 'C/Rust 密码内核 → 规范化摘要与 Merkle 树校验', '立即中止执行并排查包来源，禁止运行未重签的脚本'),
  ('SF-POL-008', 'SF-TERM-ERR-08', 'CRITICAL'::severity_level, '【签名核验未通过】', '经典或后量子双签名未通过恒定时间校验', 'C 恒定时间算子 / C++ HSM 批量验签', '核对发布者证书指纹是否匹配，确认密钥未损坏或轮换'),
  ('SF-POL-009', 'SF-TERM-ERR-09', 'CRITICAL'::severity_level, '【旧包防预言机拦截】', '旧版清单 SHA-256 与预期不符，拒绝代签升级为后量子包', 'Java PKI 升级中台 → 旧包完整性前置核验', '请提供原始未篡改的旧版 manifest.json 及其哈希凭据'),
  ('SF-POL-010', 'SF-TERM-ERR-10', 'HIGH'::severity_level, '【未登记证书拦截】', '签名所用证书指纹未在可信 PKI 名录登记或已被吊销', 'Java PKI / Python 门禁 → 证书信任锚核验', '请先在 Java PKI 登记有效混合证书并同步信任锚')
ON CONFLICT (policy_code) DO NOTHING;
