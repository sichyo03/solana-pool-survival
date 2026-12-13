# TRACE — build log (13 Dec 2026)

- Read Analytics track listing; 3-AI discussion first (Groq + OpenRouter
  answered, Gemini timed out twice): strongest angle = new-pool survival
  population study, distinct from our per-token DD agent and trading ledger.
- Probed endpoints live: new_pools pages move ~20 pools/minute (24h cohort
  impossible by paging); megafilter pool_created_hour_min/max works and
  returns reserve from ~$0, so the cohort is not pre-filtered to winners.
- First cohort (newest-first paging) was a ~100-second launch slice — fixed
  by sampling five age bands separately, which also yields the survival curve.
- vol_h1 was zero for nearly all pools older than 12h; "still trading" uses
  6h volume ≥ $50 instead, stated in methodology.
- Live run 2026-12-13 15:47 UTC: 200 pools, 35 alive (18%), survival 45%
  (1–6h) → 38% (6–12h) → 0% (12–24h) → 2% (24–48h); 77 zombies, 26 ghosts.
- Screenshots via Playwright headless shell; report verified visually.
