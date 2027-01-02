import { defineStore } from "pinia";

export interface PolicyTraceView {
  policyCode: string;
  spokenTitle: string;
  spokenReason: string;
  traceOrigin: string;
  remediation: string;
}

export interface VisualIndexLogRow {
  indexId: string;
  stage: "INGRESS" | "ALIGN" | "VERIFY" | "EXEC" | "UPGRADE";
  outcome: "PASS" | "BLOCK";
  principal: string;
  schemaId: string;
  alg: string;
  envelopeHashPrefix: string;
  parentHashPrefixes: string[];
  policyTrace?: PolicyTraceView;
}

export const usePqcGovernanceStore = defineStore("pqcGovernance", {
  state: () => ({
    defaultMode: "HYBRID" as "HYBRID" | "PURE_PQC",
    cbomCoveragePercent: 100,
    filterPolicyCode: "",
    indexedLogs: [] as VisualIndexLogRow[],
  }),
  getters: {
    filteredLogs(state): VisualIndexLogRow[] {
      if (!state.filterPolicyCode) return state.indexedLogs;
      return state.indexedLogs.filter(
        (r) =>
          r.indexId.includes(state.filterPolicyCode) ||
          r.policyTrace?.policyCode.includes(state.filterPolicyCode)
      );
    },
  },
  actions: {
    togglePurePqc(enabled: boolean) {
      this.defaultMode = enabled ? "PURE_PQC" : "HYBRID";
    },
    appendLog(row: VisualIndexLogRow) {
      this.indexedLogs.unshift(row);
    },
  },
});
