<script setup lang="ts">
import { usePqcGovernanceStore } from "./stores/pqcGovernance";
const store = usePqcGovernanceStore();
</script>

<template>
  <main style="font-family: system-ui, sans-serif; padding: 24px; max-width: 1040px; margin: 0 auto;">
    <h1>SkillFlow-PQC v3.1 可视索引日志与政策溯源控制台</h1>
    <p>
      当前策略：<strong>{{ store.defaultMode }}</strong> ｜ CBOM 覆盖率：<strong>{{ store.cbomCoveragePercent }}%</strong>
    </p>
    <div style="display: flex; gap: 12px; margin: 16px 0;">
      <button @click="store.togglePurePqc(store.defaultMode === 'HYBRID')">切换混合 / 纯 PQC 灰度</button>
      <input v-model="store.filterPolicyCode" placeholder="按索引号 SF-IDX- 或政策码 SF-POL- 检索…" style="flex: 1; padding: 6px 10px;" />
    </div>
    <section>
      <h2>可视索引审计流</h2>
      <p v-if="store.filteredLogs.length === 0">暂无匹配索引日志，等待 Go PQ-TLS 网关或 Python 编排层推送…</p>
      <div v-for="row in store.filteredLogs" :key="row.indexId" style="border: 1px solid #d0d7de; border-radius: 8px; padding: 12px; margin-bottom: 10px;">
        <div>
          <strong>[{{ row.indexId }}]</strong>
          <span>[{{ row.outcome }}]</span>
          <span>[{{ row.stage }}]</span>
          主体：{{ row.principal }} ｜ 契约：{{ row.schemaId }} ｜ 算法：{{ row.alg }} ｜ 信封：{{ row.envelopeHashPrefix }}
        </div>
        <div v-if="row.policyTrace" style="margin-top: 6px; color: #b42318;">
          {{ row.policyTrace.policyCode }} {{ row.policyTrace.spokenTitle }} {{ row.policyTrace.spokenReason }}<br />
          <small>溯源：{{ row.policyTrace.traceOrigin }} ｜ 处置：{{ row.policyTrace.remediation }}</small>
        </div>
      </div>
    </section>
  </main>
</template>
