package scheduler

import (
	"bufio"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
)

// warnServiceCallEntry mirrors one line of data/diagnostics/warn_service_calls.jsonl
// (written by src/services/official_alerts/warn_egress.py's cached_fetch(),
// Issue #1348 / #1422 S1). Only the fields needed for WarnServiceHealth are
// decoded. Ok is a pointer so older, pre-#1422-S1 lines (no "ok" key) are
// distinguishable from an explicit false and can be skipped (s. spec Known
// Limitations "Übergangsfenster nach Deploy").
// Drift/HasWarning belong to the zone-drift event lines written by
// warn_egress.py's log_zone_drift() (Issue #1434 S1): those carry no "ok" but
// a non-empty "drift" — that pair is what tells them apart from pre-#1422-S1
// lines, which also lack "ok" and must stay silently skipped.
type warnServiceCallEntry struct {
	Service       string `json:"service"`
	CacheHit      bool   `json:"cache_hit"`
	Ok            *bool  `json:"ok"`
	SelfThrottled bool   `json:"self_throttled"`
	Ts            string `json:"ts"`
	Drift         string `json:"drift"`
	HasWarning    bool   `json:"has_warning"`
}

// canonicalWarnServiceName returns the prefix before the first ':' in a warn
// service identifier (e.g. "meteoalarm:AT:p1" -> "meteoalarm"); a service
// name without ':' is returned unchanged. Issue #1422 S2.
// Exception (#3835): "meteoalarm_feed:<Land>" keeps the country, so each
// country's feed health is tracked on its own (e.g. "meteoalarm_feed:AT:x"
// -> "meteoalarm_feed:AT"); "meteoalarm_feed" without country stays as is.
func canonicalWarnServiceName(service string) string {
	const feedPrefix = "meteoalarm_feed:"
	if rest, ok := strings.CutPrefix(service, feedPrefix); ok {
		if idx := strings.IndexByte(rest, ':'); idx >= 0 {
			rest = rest[:idx]
		}
		return feedPrefix + rest
	}
	if idx := strings.IndexByte(service, ':'); idx >= 0 {
		return service[:idx]
	}
	return service
}

// warnServiceAgg accumulates the per-canonical-service aggregate while
// scanning the journal once.
type warnServiceAgg struct {
	lastSuccessAt string
	haveSuccess   bool
	lastAttemptAt string
	haveAttempt   bool
	selfThrottled bool

	// Zone-drift counters (Issue #1434 S2), fed by a separate line kind and
	// deliberately kept apart from the outage fields above: a drift line is
	// neither an attempt nor a success.
	//
	// The counters are occurrences within the retention window (current
	// journal plus ONE predecessor generation warn_service_calls.jsonl.1,
	// Issue #2224), not cumulative since the first write.
	//
	// One timestamp PER category, never a shared maximum (F001): a counter
	// stays hot for the whole retention window, so check-gregor20.sh can only
	// escape a permanently hot ERROR threshold via a freshness check — and a
	// shared maximum would make a long-fixed occurrence with warning look
	// fresh as soon as a harmless one without warning arrives.
	driftWithWarning     int
	driftWithoutWarning  int
	lastWithWarningAt    string
	lastWithoutWarningAt string
	haveDrift            bool
}

// aggregateWarnServiceCalls scans path (data/diagnostics/warn_service_calls.jsonl)
// and returns one warnServiceAgg per canonical service name, plus whether the
// file exists but could not be read (Issue #1422 AC-7: a genuine read error —
// e.g. path is a directory — must be distinguishable from "file does not
// exist yet"). Fail-soft on individual corrupt lines, exactly like
// findLastBriefingProviderError.
//
// Only lines with cache_hit=false AND a present "ok" field count (a cache hit
// is not a new answer from the provider; pre-#1422-S1 lines without "ok" are
// skipped entirely — s. spec "Übergangsfenster nach Deploy").
//
// The same single scan also picks up the zone-drift event lines of Issue #1434
// S1 (no "ok", but a "drift" direction) into separate counters; they never
// touch the outage fields (s. AC-7).
//
// Issue #2224: the journal rotates into ONE predecessor generation
// (path + ".1"). The current file is opened FIRST (descriptor held), the
// predecessor SECOND: a rotation between the two opens then makes ".1" the
// very file already open, which os.SameFile detects so it is not counted
// twice — the reverse order would lose the freshly renamed file. Both files
// run through the same line scanner; aggregation takes per-service maxima,
// so the read order does not change the result. A missing file of either
// generation is legitimate; any other open or scan error of either sets the
// error flag while the aggregates of the readable file are kept.
func aggregateWarnServiceCalls(path string) (map[string]*warnServiceAgg, bool) {
	aggs := map[string]*warnServiceAgg{}

	files, readErr := openJournalGenerations(path)
	defer closeJournalFiles(files)
	for _, f := range files {
		if scanWarnServiceCalls(f, aggs) != nil {
			readErr = true
		}
	}
	return aggs, readErr
}

// scanWarnServiceCalls feeds every line of f into aggs. Fail-soft on
// individual corrupt lines; returns the scanner error, if any. A path
// pointing at a directory opens fine but fails on the first Read (Linux:
// EISDIR) — that surfaces here, distinct from os.IsNotExist on open.
func scanWarnServiceCalls(f *os.File, aggs map[string]*warnServiceAgg) error {
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		var entry warnServiceCallEntry
		if err := json.Unmarshal(scanner.Bytes(), &entry); err != nil {
			continue // skip corrupt line, keep scanning
		}
		applyWarnServiceEntry(aggs, entry)
	}
	return scanner.Err()
}

// warnAggFor returns (creating if needed) the aggregate of the canonical
// service name.
func warnAggFor(aggs map[string]*warnServiceAgg, service string) *warnServiceAgg {
	name := canonicalWarnServiceName(service)
	agg, ok := aggs[name]
	if !ok {
		agg = &warnServiceAgg{}
		aggs[name] = agg
	}
	return agg
}

// applyWarnServiceEntry folds one decoded journal line into aggs.
func applyWarnServiceEntry(aggs map[string]*warnServiceAgg, entry warnServiceCallEntry) {
	// Zone-drift event line (Issue #1434 S2): no "ok" AND a "drift"
	// direction. Counted separately and never as attempt/success — a
	// pre-#1422-S1 line (no "ok", no "drift") still falls through to
	// the skip below.
	if entry.Ok == nil && entry.Drift != "" {
		applyZoneDriftEntry(aggs, entry)
		return
	}
	if entry.CacheHit || entry.Ok == nil {
		return
	}

	agg := warnAggFor(aggs, entry.Service)
	if !agg.haveAttempt || entry.Ts > agg.lastAttemptAt {
		agg.lastAttemptAt = entry.Ts
		agg.haveAttempt = true
		agg.selfThrottled = entry.SelfThrottled
	}
	if *entry.Ok && (!agg.haveSuccess || entry.Ts > agg.lastSuccessAt) {
		agg.lastSuccessAt = entry.Ts
		agg.haveSuccess = true
	}
}

// applyZoneDriftEntry counts one zone-drift event line (Issue #1434 S2).
func applyZoneDriftEntry(aggs map[string]*warnServiceAgg, entry warnServiceCallEntry) {
	// No usable ts — missing, empty or whitespace only — drops the line like
	// a corrupt one (F004/F005). It is not producible via log_zone_drift() at
	// all (ts is mandatory there), so this only happens on journal corruption
	// — and of the two possible states, "no finding" is the honest one: a
	// count without a point in time is a call to action a freshness filter
	// cannot act on, so the finding would vanish silently. Whitespace would
	// even sort as "ancient" in the lexicographic comparisons below.
	if strings.TrimSpace(entry.Ts) == "" {
		return
	}
	agg := warnAggFor(aggs, entry.Service)
	if entry.HasWarning {
		agg.driftWithWarning++
		if entry.Ts > agg.lastWithWarningAt {
			agg.lastWithWarningAt = entry.Ts
		}
	} else {
		agg.driftWithoutWarning++
		if entry.Ts > agg.lastWithoutWarningAt {
			agg.lastWithoutWarningAt = entry.Ts
		}
	}
	agg.haveDrift = true
}

// nilIfEmpty renders an unset timestamp as JSON null instead of "", which
// would read like a timestamp to a consumer.
func nilIfEmpty(ts string) any {
	if ts == "" {
		return nil
	}
	return ts
}

// WarnServiceHealth aggregates raw call outcomes per canonical warn service
// (Issue #1422 S2) directly from data/diagnostics/warn_service_calls.jsonl,
// read from s.store.DataDir, analog BriefingHealth(): no Python HTTP call, no
// login required. The former MeteoAlarm daily-budget mirror
// ("meteoalarm_budget") was removed together with the EDR class (#2266); a
// leftover data/diagnostics/meteoalarm_budget.json is ignored.
//
// Deliberately raw timestamps/flags only, no threshold decision (s. spec
// "Bewusste Design-Entscheidung — nur Rohdaten, keine Schwelle"): the 3h
// alarming threshold lives in henemm-infra's check-gregor20.sh (Teil B),
// exactly like the existing provider_error_streak_since pattern.
//
// A service that was never called in the entire journal does not appear as
// a key at all (no fabricated failure, s. AC-5). A missing journal file
// yields an empty map (s. AC-... legitimate fresh-deploy state); an
// existing-but-unreadable journal additionally sets "journal_read_error":
// true (s. AC-7) — explicitly distinct from "never written".
//
// Issue #1434 S2 adds, per service and only when at least one occurrence was
// observed, "zone_drift": {unmapped_with_warning, unmapped_without_warning,
// last_with_warning_at, last_without_warning_at} — raw counters again, the
// ERROR/WARN threshold stays in henemm-infra's check-gregor20.sh. The
// timestamps are per category so that side can tell a stale finding from a
// fresh one (F001). Since Issue #2224 the counters are occurrences within the
// retention window (current journal plus one predecessor generation ".1").
func (s *Scheduler) WarnServiceHealth() map[string]any {
	result := map[string]any{}

	if s.store == nil {
		return result
	}

	journalPath := filepath.Join(s.store.DataDir, "diagnostics", "warn_service_calls.jsonl")
	aggs, readErr := aggregateWarnServiceCalls(journalPath)
	if readErr {
		result["journal_read_error"] = true
	}
	for name, agg := range aggs {
		entry := map[string]any{
			"last_attempt_at": nil,
			"self_throttled":  agg.selfThrottled,
			"last_success_at": nil,
		}
		if agg.haveAttempt {
			// A service known only from drift lines has no attempt at all;
			// nil says so honestly instead of an empty string that reads
			// like a timestamp.
			entry["last_attempt_at"] = agg.lastAttemptAt
		}
		if agg.haveSuccess {
			entry["last_success_at"] = agg.lastSuccessAt
		}
		if agg.haveDrift {
			// The whole block is absent without a single occurrence (s. AC-6):
			// a zero would be indistinguishable from a real finding. INSIDE
			// the block, a category without occurrence is nil next to its 0 —
			// unambiguous, and it keeps a freshness check from reading a
			// stamp that belongs to the other category (F001).
			entry["zone_drift"] = map[string]any{
				"unmapped_with_warning":    agg.driftWithWarning,
				"unmapped_without_warning": agg.driftWithoutWarning,
				"last_with_warning_at":     nilIfEmpty(agg.lastWithWarningAt),
				"last_without_warning_at":  nilIfEmpty(agg.lastWithoutWarningAt),
			}
		}
		result[name] = entry
	}

	return result
}
