package main

import (
	"crypto/tls"
	"encoding/json"
	"log"
	"net/http"
	"sync"

	"github.com/gban55685-star/skillflow-pqc/services/go-pqtls-gateway/internal/auth"
)

const MaxPqcPayloadBytes = 16 << 20 // 16 MiB for ML-DSA / SLH-DSA envelopes

type ShortLinkRecord struct {
	ShortID       string `json:"short_id"`
	WorkflowID    string `json:"workflow_id"`
	SchemaSHA3    string `json:"schema_sha3_256"`
	EnvelopeSHA3  string `json:"envelope_sha3_256"`
	EnvelopeBytes []byte `json:"envelope_bytes"`
}

func main() {
	guard := auth.NewReplayGuard()
	var storeMu sync.RWMutex
	shortStore := map[string]ShortLinkRecord{}

	mux := http.NewServeMux()
	mux.HandleFunc("/v1/inputs/submit", func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, MaxPqcPayloadBytes)
		var req struct {
			Auth          auth.CallerAuth `json:"auth"`
			RequiredScope string          `json:"required_scope"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "invalid json", http.StatusBadRequest)
			return
		}
		if req.RequiredScope == "" {
			req.RequiredScope = "data:ingest"
		}
		if err := guard.ValidateAndRecord(req.Auth, req.RequiredScope, auth.NowUnix()); err != nil {
			http.Error(w, err.Error(), http.StatusForbidden)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"status":"accepted_for_rust_pqc_verify"}`))
	})

	// QR/Short-link resolver: QR holds sf://f/<short_id>?h=<sha3_prefix> (<120B),
	// client fetches full PqcEnvelope over X25519MLKEM768 PQ-TLS.
	mux.HandleFunc("/sf/f/", func(w http.ResponseWriter, r *http.Request) {
		id := r.URL.Path[len("/sf/f/"):]
		storeMu.RLock()
		rec, ok := shortStore[id]
		storeMu.RUnlock()
		if !ok {
			http.Error(w, "short link not found", http.StatusNotFound)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(rec)
	})

	tlsCfg := &tls.Config{
		MinVersion: tls.VersionTLS13,
		CurvePreferences: []tls.CurveID{
			tls.X25519MLKEM768,
			tls.X25519,
		},
		ClientAuth: tls.RequireAndVerifyClientCert,
	}

	srv := &http.Server{
		Addr:      ":8443",
		Handler:   mux,
		TLSConfig: tlsCfg,
	}
	log.Println("SkillFlow Go PQ-TLS Gateway configured (X25519MLKEM768 + mTLS + 16MiB frame limit) on :8443")
	_ = srv
}
