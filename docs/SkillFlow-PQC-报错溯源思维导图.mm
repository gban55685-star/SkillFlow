<?xml version="1.0" encoding="UTF-8"?>
<map version="1.0.1">
  <node TEXT="SkillFlow-PQC 报错分析与可视索引日志溯源">
    <node TEXT="1. 可视索引日志结构（可视溯源引）" POSITION="right">
      <node TEXT="索引号：SF-IDX-0001 全局递增，支持 JSONL / Vue / PostgreSQL 秒级检索"/>
      <node TEXT="阶段徽章：INGRESS 入站 | ALIGN 对齐 | VERIFY 验签 | EXEC 执行 | UPGRADE 升级"/>
      <node TEXT="判定结果：PASS（SF-POL-000 校验放行） / BLOCK（触发政策口语拦截）"/>
      <node TEXT="血缘父链：当前信封前缀 ← 上游父信封前缀（定位因果来源）"/>
    </node>
    <node TEXT="2. 身份与权限类报错（抗量门户桥 / 权证核验桥）" POSITION="right">
      <node TEXT="SF-POL-002 凭据逾契【身份凭证过期】">
        <node TEXT="溯源：Go 鉴权网关 / Rust 验签核 → 有效期校验"/>
        <node TEXT="处置：向 Java PKI 重新申请短期混合证书或刷新会话令牌"/>
      </node>
      <node TEXT="SF-POL-003 越界擅权【越权操作拦截】">
        <node TEXT="溯源：Go 网关 / Java PKI / Python 门禁 → Scope 权限校验"/>
        <node TEXT="处置：确认主体角色，在 Java PKI 策略台补授对应 Scope（如 script:exec）"/>
      </node>
      <node TEXT="SF-POL-004 旧迹复演【重放攻击拦截】">
        <node TEXT="溯源：Go 鉴权网关 / Python 入站门禁 → Nonce 滑窗去重"/>
        <node TEXT="处置：重新生成 16 字节随机 Nonce 并重新签名提交"/>
      </node>
      <node TEXT="SF-POL-010 无籍孤证【未登记证书拦截】">
        <node TEXT="溯源：Java PKI / Python 门禁 → 证书信任锚核验"/>
        <node TEXT="处置：在 Java PKI 登记有效混合证书并同步信任锚"/>
      </node>
    </node>
    <node TEXT="3. 契约与血缘对齐类报错（契约模版耦 / 血缘父链耦）" POSITION="left">
      <node TEXT="SF-POL-005 形制失谐【输入契约不对齐】">
        <node TEXT="溯源：Rust 验签核 → Schema 契约对齐与同规尺规校验"/>
        <node TEXT="处置：核对 workflow.json InputSpec，检查 RFC 8785 JCS 与 CSV BOM/CRLF"/>
      </node>
      <node TEXT="SF-POL-006 血脉断链【血缘父链断裂】">
        <node TEXT="溯源：Python 编排层 / Rust 验签核 → 父哈希链校验"/>
        <node TEXT="处置：先对上游原始输入完成入站签封，并将父哈希写入信封"/>
      </node>
    </node>
    <node TEXT="4. 密码与完整性类报错（恒时零化桥 / 硬钥批验桥 / 规整直通桥）" POSITION="left">
      <node TEXT="SF-POL-001 降格僭越【密码降级拦截】">
        <node TEXT="溯源：C/Rust 单一密码内核 → 信封头算法与 OID 白名单"/>
        <node TEXT="处置：切换为 Ed25519+ML-DSA-65 或 SLH-DSA-SHA2-128s 后重签"/>
      </node>
      <node TEXT="SF-POL-007 载荷蚀变【内容或脚本篡改拦截】">
        <node TEXT="溯源：C/Rust 密码内核 → 规范化摘要与树根契印（Merkle 树）校验"/>
        <node TEXT="处置：立即中止执行，排查数据文件或 scripts/ 篡改源，严禁运行未重签脚本"/>
      </node>
      <node TEXT="SF-POL-008 双签失验【签名核验未通过】">
        <node TEXT="溯源：C 恒定时间算子 sf_ct_memcmp / C++ HSM 批量验签"/>
        <node TEXT="处置：核对发布者证书指纹与 HSM 槽位密钥是否一致或轮换"/>
      </node>
      <node TEXT="SF-POL-009 伪旧诱签【旧包防预言机拦截】">
        <node TEXT="溯源：Java PKI 升级中台 → 旧包 SHA-256 前置完整性核验"/>
        <node TEXT="处置：拒绝代签升级，核验旧版 manifest.json 原始来源与历史哈希"/>
      </node>
    </node>
    <node TEXT="5. 故障传导与快速排查路径" POSITION="left">
      <node TEXT="传导链 1：形制失谐（SF-POL-005）→ 未拦截则演变为载荷蚀变（SF-POL-007）"/>
      <node TEXT="传导链 2：无籍孤证（SF-POL-010）→ 无法定位公钥锚 → 双签失验（SF-POL-008）"/>
      <node TEXT="传导链 3：血脉断链（SF-POL-006）→ 禁止进入高权脚本域 → 越界擅权（SF-POL-003）"/>
      <node TEXT="三步定位：1. 查 SF-IDX 索引号 → 2. 查 Postgres v_error_full_provenance → 3. 跑黄金校准集复现"/>
    </node>
  </node>
</map>
