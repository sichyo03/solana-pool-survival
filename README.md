# Dead on Arrival — Solana New-Pool Survival Study

**How many new Solana pools are still alive a day later?** This tool samples
200 Solana pools across five age bands (1–6h, 6–12h, 12–24h, 24–36h, 36–48h)
from the CoinGecko onchain megafilter and publishes a data story: a survival
curve by pool age, a survival funnel, survivor-vs-casualty medians, survival
by DEX venue, and the raw cohort (JSON + CSV) so anyone can re-cut the numbers.

Sample run (2026-12-13 15:47 UTC, committed in `report.html`): **45% of pools
aged 1–6h were alive; by 24–48h only ~2% were.** 77 of 200 pools were zombies
(liquidity present, nobody trading) and 26 were ghosts (trading on near-zero
liquidity). It is a population study for readers — no per-token verdicts, no
buy/sell signals.

![Survival curve](screenshots/1-hero-survival-curve.png)
![Funnel and medians](screenshots/2-funnel-medians.png)
![Venue breakdown and methodology](screenshots/3-venue-methodology.png)

## Run it

No dependencies (Python 3 standard library only).

```bash
# Live fetch with your own CoinGecko API key
COINGECKO_API_KEY=your_key_here python3 survival.py

# Or re-render the committed sample snapshot, no key needed
python3 survival.py --from-snapshot data/cohort.json
```

Outputs: `report.html` (publishable page), `report.md` (newsletter edition),
`data/cohort.json` (raw snapshot), `data/cohort.csv` (one row per pool).
See `.env.example`.

## How CoinGecko API is used

- `GET /onchain/pools/megafilter?networks=solana&pool_created_hour_min=…&pool_created_hour_max=…`
  — cohort sampling per age band (reserve, volume windows, transactions,
  unique traders, DEX venue, pool creation time).
- `GET /onchain/networks/solana/tokens/{mint}/info` — holder count, top-10
  holder concentration, mint/freeze authority for a stratified 40-pool sample.
- Derived metrics computed locally: alive/thriving/zombie/ghost classification,
  survival curve by age, funnel, volume-decay ratio (last 6h vs hourly
  average), survivor-vs-casualty medians, reserve concentration.
- Data attributed to CoinGecko in every output, per the attribution guide.

## How Solana is used

The entire cohort is Solana onchain data: DEX pools across pump-fun, PumpSwap,
Meteora, Raydium and others, with Solana token holder/security enrichment.
The question it answers — how fast Solana launches die — only exists on Solana's
launchpad ecosystem.

## Methodology & limits

"Alive" = reserve ≥ $1,000 **and** ≥ $50 traded in the last 6 hours;
"thriving" raises reserve to ≥ $10,000. Thresholds are explicit constants at
the top of `survival.py`. Limits: one snapshot (age bands are separate cohorts
sampled at the same moment, not the same pools tracked over time); megafilter
only indexes pools CoinGecko tracks; holder enrichment is a stratified sample.
Re-running daily turns this into a longitudinal series — the snapshot format is
the archive.

Built during the CoinGecko Long Tail hackathon (Analytics, Data & Media track),
December 2026. Different project from our AI Agents and Trading track entries:
those judge/score individual tokens; this one studies the launch population.
