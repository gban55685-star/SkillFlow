package auth

import (
	"errors"
	"sync"
	"time"
)

var (
	ErrExpired       = errors.New("caller auth token expired")
	ErrNonceReplayed = errors.New("caller nonce replayed")
	ErrMissingScope  = errors.New("caller lacks required scope")
)

type CallerAuth struct {
	PrincipalID     string   `json:"principal_id"`
	CertFingerprint string   `json:"cert_fingerprint"`
	Scopes          []string `json:"scopes"`
	IssuedAtUnix    int64    `json:"issued_at_unix"`
	ExpiresAtUnix   int64    `json:"expires_at_unix"`
	NonceHex        string   `json:"nonce_hex"`
}

type ReplayGuard struct {
	mu   sync.Mutex
	seen map[string]int64
}

func NewReplayGuard() *ReplayGuard {
	return &ReplayGuard{seen: make(map[string]int64)}
}

func (g *ReplayGuard) ValidateAndRecord(a CallerAuth, requiredScope string, now int64) error {
	if now > a.ExpiresAtUnix {
		return ErrExpired
	}
	hasScope := false
	for _, s := range a.Scopes {
		if s == requiredScope {
			hasScope = true
			break
		}
	}
	if !hasScope {
		return ErrMissingScope
	}
	g.mu.Lock()
	defer g.mu.Unlock()
	for k, exp := range g.seen {
		if exp < now {
			delete(g.seen, k)
		}
	}
	key := a.PrincipalID + ":" + a.NonceHex
	if _, exists := g.seen[key]; exists {
		return ErrNonceReplayed
	}
	g.seen[key] = a.ExpiresAtUnix
	return nil
}

func NowUnix() int64 { return time.Now().Unix() }
