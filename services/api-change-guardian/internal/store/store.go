package store

import (
	"context"
	"encoding/json"
	"fmt"

	"github.com/jackc/pgx/v5/pgxpool"
	"go.uber.org/zap"

	"github.com/srecopilot/api-change-guardian/internal/models"
)

type Store struct {
	pool *pgxpool.Pool
	log  *zap.Logger
}

func New(dsn string, log *zap.Logger) (*Store, error) {
	if dsn == "" {
		// In-memory stub (no-op) for dev: return store with nil pool
		return &Store{pool: nil, log: log}, nil
	}
	pool, err := pgxpool.New(context.Background(), dsn)
	if err != nil {
		return nil, err
	}
	return &Store{pool: pool, log: log}, nil
}

func (s *Store) Close() {
	if s.pool != nil {
		s.pool.Close()
	}
}

func (s *Store) InsertFinding(ctx context.Context, f models.Finding) error {
	if s.pool == nil {
		return nil
	}
	b, _ := json.Marshal(f.Evidence)
	_, err := s.pool.Exec(ctx, `
		INSERT INTO api_guardian_findings (id, service, endpoint, risk, evidence, suggested_fix)
		VALUES ($1,$2,$3,$4,$5,$6)
	`, f.ID, f.Service, f.Endpoint, f.Risk, string(b), f.SuggestedFix)
	return err
}

func (s *Store) ListFindings(ctx context.Context, service, risk string) ([]models.Finding, error) {
	if s.pool == nil {
		return []models.Finding{}, nil
	}
	q := `SELECT id, service, endpoint, risk, evidence, suggested_fix, created_at FROM api_guardian_findings WHERE 1=1`
	args := []any{}

	if service != "" {
		q += fmt.Sprintf(" AND service = $%d", len(args)+1)
		args = append(args, service)
	}
	if risk != "" {
		q += fmt.Sprintf(" AND risk = $%d", len(args)+1)
		args = append(args, risk)
	}

	rows, err := s.pool.Query(ctx, q, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	out := []models.Finding{}
	for rows.Next() {
		var f models.Finding
		var evidence string
		if err := rows.Scan(&f.ID, &f.Service, &f.Endpoint, &f.Risk, &evidence, &f.SuggestedFix, &f.CreatedAt); err != nil {
			return nil, err
		}
		_ = json.Unmarshal([]byte(evidence), &f.Evidence)
		out = append(out, f)
	}
	return out, nil
}

