# SUBMISSION — CoinGecko Long Tail, Analytics/Data/Media track
Deadline: 16 Dec 2026 06:59 WIB. Submit from phone (Earn login blocked in Muse browser).

## Form fields (copy-paste)
- **Project name:** Dead on Arrival — Solana New-Pool Survival Study
- **Live app / demo link:** https://github.com/sichyo03/solana-pool-survival (report.html in repo; open raw via GitHub Pages if enabled)
- **GitHub repo:** https://github.com/sichyo03/solana-pool-survival
- **Demo video:** (paste X/YouTube link after upload)
- **Description:** A data-story generator that samples 200 Solana pools across five age bands (1–48h) from the CoinGecko onchain megafilter and publishes a survival study: survival curve by pool age, survival funnel, survivor-vs-casualty medians, survival by DEX venue, plus raw cohort JSON/CSV. Sample run: 45% of pools aged 1–6h alive, ~2% after 24h; 77 zombies, 26 ghosts. Population insight for readers, no per-token signals. Python stdlib only, re-runnable with any CoinGecko key or offline from the committed snapshot.
- **How CoinGecko API is used:** onchain megafilter cohort sampling per age band + token info (holders, top-10 concentration, mint/freeze authority) enrichment; derived survival/decay/concentration metrics computed locally; attributed in outputs.
- **How Solana is used:** entire cohort is Solana onchain DEX pool data (pump-fun, PumpSwap, Meteora, Raydium…); the launch-survival question is Solana-specific.
- **Anything else:** Different project from our AI Agents (token DD agent) and Trading (screener + decision ledger) entries — this is a read-only population study. Methodology, thresholds and limits are explicit in README/report; raw data ships with the repo so judges can re-cut every number.

## Demo video script (≤3 min, screen record report.html + terminal)
- 0:00–0:20 Hook: "45% of new Solana pools are alive at 6 hours. A day later, 2%. We measured it." Show hero + survival curve.
- 0:20–0:50 Run: terminal `python3 survival.py --from-snapshot data/cohort.json`, output line cohort=200 alive=35. Mention live mode with API key, megafilter age bands.
- 0:50–1:40 Walk the report: funnel (zombies/ghosts), survivor vs casualty medians, venue table.
- 1:40–2:20 Methodology honesty: thresholds, snapshot limits, raw JSON/CSV in repo, re-cut it yourself.
- 2:20–3:00 Close: why it matters (launchpad reality check for readers/builders), repo link, CoinGecko attribution.
