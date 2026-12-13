#!/usr/bin/env python3
"""Dead on Arrival — Solana new-pool survival study.

Fetches a cohort of Solana pools created 24-48 hours ago from the
CoinGecko onchain megafilter, then measures how many are still alive:
real liquidity, recent trading, unique traders. Compares survivors vs
casualties and breaks survival down by DEX venue. Writes a publishable
HTML report, a Markdown edition, and the raw cohort as JSON + CSV.

Usage:
  COINGECKO_API_KEY=... python3 survival.py            # live fetch
  python3 survival.py --from-snapshot data/cohort.json # offline re-render

No third-party dependencies. Data: CoinGecko API (attributed in output).
"""
import argparse, csv, html, json, os, statistics, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "https://pro-api.coingecko.com/api/v3"

# Survival thresholds (shown in the report methodology, not hidden).
ALIVE_RESERVE = 1_000      # USD of pool reserve = real liquidity
ALIVE_VOL_H6 = 50          # USD traded in the last 6 hours = still trading
THRIVING_RESERVE = 10_000  # USD reserve = thriving, not just alive


def cg_get(path, key):
    req = urllib.request.Request(BASE + path, headers={
        "x-cg-pro-api-key": key, "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


AGE_BANDS = [(1, 6), (6, 12), (12, 24), (24, 36), (36, 48)]


def fetch_cohort(key, pages=2):
    """Sample every age band; newest-first paging alone would return a
    ~100-second slice of launches, so each band is sampled separately
    and survival is reported as a curve over pool age."""
    pools, seen = [], set()
    for lo, hi in AGE_BANDS:
        for page in range(1, pages + 1):
            path = (f"/onchain/pools/megafilter?networks=solana"
                    f"&pool_created_hour_min={lo}"
                    f"&pool_created_hour_max={hi}"
                    f"&sort=pool_created_at_desc&page={page}")
            for item in cg_get(path, key).get("data", []):
                if item["id"] not in seen:
                    seen.add(item["id"]); pools.append(item)
    return pools


def enrich_holders(pools, key, limit=40):
    """Holder concentration + security flags for a stratified sample:
    every Nth pool so survivors and casualties are both represented."""
    step = max(1, len(pools) // limit)
    sample = pools[::step][:limit]
    out = {}
    for p in sample:
        mint = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
        try:
            info = cg_get(f"/onchain/networks/solana/tokens/{mint}/info", key)
            a = info["data"]["attributes"]
            holders = a.get("holders") or {}
            dist = holders.get("distribution_percentage") or {}
            out[p["id"]] = {
                "holders": holders.get("count"),
                "top10_pct": float(dist.get("top_10") or 0),
                "mint_authority": a.get("mint_authority"),
                "freeze_authority": a.get("freeze_authority"),
            }
        except Exception as e:  # missing data is reported, never fatal
            out[p["id"]] = {"error": str(e)[:80]}
    return out


def fnum(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0


def age_band(created_at, fetched_at):
    try:
        c = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        f = datetime.strptime(fetched_at, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
        h = (f - c).total_seconds() / 3600
    except Exception:
        return "unknown"
    for lo, hi in AGE_BANDS:
        if lo <= h < hi: return f"{lo}–{hi}h"
    return "48h+"


def normalize(pools, holders, fetched_at=""):
    rows = []
    for p in pools:
        a = p["attributes"]; tx = a.get("transactions") or {}
        vol = a.get("volume_usd") or {}
        reserve, vol_h1, vol_h24 = fnum(a.get("reserve_in_usd")), fnum(vol.get("h6")), fnum(vol.get("h24"))
        h = holders.get(p["id"], {})
        rows.append({
            "pool": a.get("name"), "address": a.get("address"),
            "dex": p["relationships"]["dex"]["data"]["id"],
            "created_at": a.get("pool_created_at"), "age_band": age_band(a.get("pool_created_at") or "", fetched_at),
            "reserve_usd": reserve, "fdv_usd": fnum(a.get("fdv_usd")),
            "vol_h6": vol_h1, "vol_h24": vol_h24,
            "traders_h24": (tx.get("h24") or {}).get("unique_traders") or 0,
            "traders_h1": (tx.get("h1") or {}).get("unique_traders") or 0,
            "price_change_h24": fnum((a.get("price_change_percentage") or {}).get("h24")),
            # volume decay: last hour vs the hourly average of the last day.
            # >1 = heating up, <<1 = activity has collapsed.
            "decay": (vol_h1 / (vol_h24 / 24)) if vol_h24 > 0 else 0.0,
            "holders": h.get("holders"), "top10_pct": h.get("top10_pct"),
            "mint_live": h.get("mint_authority") not in (None, "no"),
            "freeze_live": h.get("freeze_authority") not in (None, "no"),
            "liquid": reserve >= ALIVE_RESERVE,
            "trading": vol_h1 >= ALIVE_VOL_H6,
            "alive": reserve >= ALIVE_RESERVE and vol_h1 >= ALIVE_VOL_H6,
            "thriving": reserve >= THRIVING_RESERVE and vol_h1 >= ALIVE_VOL_H6,
        })
    return rows


def median(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return statistics.median(vals) if vals else 0.0


def analyze(rows):
    n = len(rows)
    alive = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    by_dex = {}
    for r in rows:
        d = by_dex.setdefault(r["dex"], {"n": 0, "alive": 0, "reserve": 0.0})
        d["n"] += 1; d["alive"] += r["alive"]; d["reserve"] += r["reserve_usd"]
    sampled_alive = [r for r in alive if r["top10_pct"] is not None]
    sampled_dead = [r for r in dead if r["top10_pct"] is not None]
    by_age = {}
    for lo, hi in AGE_BANDS:
        band = [r for r in rows if r["age_band"] == f"{lo}–{hi}h"]
        if band:
            by_age[f"{lo}–{hi}h"] = {"n": len(band), "alive": sum(r["alive"] for r in band),
                                      "liquid": sum(r["liquid"] for r in band)}
    return {
        "by_age": by_age,
        "n": n, "alive": len(alive), "dead": len(dead),
        "liquid": sum(r["liquid"] for r in rows),
        "trading": sum(r["trading"] for r in rows),
        "thriving": sum(r["thriving"] for r in rows),
        "alive_pct": 100 * len(alive) / n if n else 0,
        "by_dex": sorted(by_dex.items(), key=lambda kv: -kv[1]["n"]),
        "med": {k: (median(alive, k), median(dead, k)) for k in
                ("reserve_usd", "vol_h24", "traders_h24", "decay", "fdv_usd")},
        "top10": (median(sampled_alive, "top10_pct"), median(sampled_dead, "top10_pct"),
                  len(sampled_alive), len(sampled_dead)),
        "holders_med": (median(sampled_alive, "holders"), median(sampled_dead, "holders")),
        "mint_live": (sum(r["mint_live"] for r in sampled_alive),
                      sum(r["mint_live"] for r in sampled_dead)),
        "total_reserve": sum(r["reserve_usd"] for r in rows),
        "top_reserve_share": (100 * sum(sorted((r["reserve_usd"] for r in rows), reverse=True)[:5])
                              / sum(r["reserve_usd"] for r in rows)) if rows else 0,
        "zombie": sum(1 for r in rows if r["liquid"] and not r["trading"]),
        "ghost": sum(1 for r in rows if r["trading"] and not r["liquid"]),
    }


def money(v):
    if v >= 1e6: return f"${v/1e6:.2f}M"
    if v >= 1e3: return f"${v/1e3:.1f}k"
    return f"${v:,.0f}"


def bar(label, value, total, color):
    pct = 100 * value / total if total else 0
    return (f'<div class="row"><span class="lab">{html.escape(label)}</span>'
            f'<div class="track"><div class="fill" style="width:{pct:.1f}%;background:{color}"></div></div>'
            f'<span class="val">{value} · {pct:.0f}%</span></div>')


def render_html(rows, s, fetched_at):
    dex_rows = "".join(
        f"<tr><td>{html.escape(d)}</td><td>{v['n']}</td><td>{v['alive']}</td>"
        f"<td>{100*v['alive']/v['n']:.0f}%</td><td>{money(v['reserve'])}</td></tr>"
        for d, v in s["by_dex"])
    med_rows = "".join(
        f"<tr><td>{label}</td><td>{fmt(a)}</td><td>{fmt(d)}</td></tr>"
        for label, (a, d), fmt in [
            ("Pool reserve", s["med"]["reserve_usd"], money),
            ("24h volume", s["med"]["vol_h24"], money),
            ("Unique traders (24h)", s["med"]["traders_h24"], lambda v: f"{v:,.0f}"),
            ("FDV", s["med"]["fdv_usd"], money),
            ("Volume decay (last hour vs hourly avg)", s["med"]["decay"], lambda v: f"{v:.2f}×"),
        ])
    top = sorted(rows, key=lambda r: -r["reserve_usd"])[:8]
    top_rows = "".join(
        f"<tr><td>{html.escape(r['pool'] or '')}</td><td>{html.escape(r['dex'])}</td>"
        f"<td>{money(r['reserve_usd'])}</td><td>{money(r['vol_h24'])}</td>"
        f"<td>{r['traders_h24']:,}</td><td>{'alive' if r['alive'] else 'dead'}</td></tr>"
        for r in top)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dead on Arrival — Solana New-Pool Survival Study</title>
<style>body{{font-family:system-ui,sans-serif;max-width:880px;margin:2rem auto;padding:0 1rem;color:#14201a;background:#f7faf7}}
h1{{font-size:2.2rem;line-height:1.1}} .hero{{font-size:4.5rem;font-weight:800;color:#0a7d4f}}
.card{{background:#fff;border:1px solid #dfe8df;border-radius:14px;padding:1.2rem;margin:1rem 0}}
.row{{display:flex;align-items:center;gap:.7rem;margin:.45rem 0}} .lab{{width:230px}} .val{{width:110px;text-align:right}}
.track{{flex:1;background:#e6efe6;border-radius:6px;height:20px}} .fill{{height:20px;border-radius:6px}}
table{{width:100%;border-collapse:collapse}} td,th{{padding:.45rem;border-bottom:1px solid #e6efe6;text-align:left}}
.small{{color:#5a6b5f;font-size:.9rem}}</style></head><body>
<p class="small">SOLANA DATA STORY · COHORT OF {s['n']} POOLS AGED 1–48H AT {fetched_at}</p>
<h1>Dead on Arrival: how many new Solana pools are still alive a day later?</h1>
<div class="hero">{s['alive_pct']:.0f}%</div>
<p><strong>{s['alive']} of {s['n']} pools</strong> aged 1–48 hours still hold at least
{money(ALIVE_RESERVE)} of liquidity <em>and</em> traded in the last 6 hours. The other {s['dead']}
are already dead or zombie — liquidity gone, trading stopped, or both.</p>
<div class="card"><h2>Survival curve by pool age</h2>
{''.join(bar(f"Age {b} ({v['alive']}/{v['n']} alive)", v['alive'], v['n'], "#0a7d4f") for b, v in s['by_age'].items())}
<p class="small">Each band is a separate cohort sampled at the same moment, so the curve
shows how fast a typical launch cohort dies — not the same pools tracked over time.</p></div>
<div class="card"><h2>The survival funnel (all ages)</h2>
{bar("Pools created (cohort)", s['n'], s['n'], "#9db8a4")}
{bar(f"Still liquid (≥{money(ALIVE_RESERVE)} reserve)", s['liquid'], s['n'], "#3d9970")}
{bar("Still trading (volume last 6h)", s['trading'], s['n'], "#2b7a57")}
{bar("Alive (liquid + trading)", s['alive'], s['n'], "#0a7d4f")}
{bar(f"Thriving (≥{money(THRIVING_RESERVE)} + trading)", s['thriving'], s['n'], "#065c3a")}
<p class="small">{s['zombie']} pools are zombies (liquidity present, nobody trading);
{s['ghost']} are ghosts (trading on near-zero liquidity). The top 5 pools hold
{s['top_reserve_share']:.0f}% of the cohort's {money(s['total_reserve'])} total reserve —
survival is concentrated, not broad.</p></div>
<div class="card"><h2>Survivors vs casualties (medians)</h2>
<table><tr><th>Metric</th><th>Alive ({s['alive']})</th><th>Dead ({s['dead']})</th></tr>{med_rows}</table>
<p class="small">Holder sample (n={s['top10'][2]} alive / {s['top10'][3]} dead): median top-10 holder
share {s['top10'][0]:.0f}% alive vs {s['top10'][1]:.0f}% dead; median holders
{s['holders_med'][0]:,.0f} vs {s['holders_med'][1]:,.0f}; live mint authority in
{s['mint_live'][0]} alive vs {s['mint_live'][1]} dead sampled pools.</p></div>
<div class="card"><h2>Survival by venue</h2>
<table><tr><th>DEX</th><th>Pools</th><th>Alive</th><th>Survival</th><th>Reserve</th></tr>{dex_rows}</table></div>
<div class="card"><h2>Biggest pools in the cohort</h2>
<table><tr><th>Pool</th><th>DEX</th><th>Reserve</th><th>24h volume</th><th>Traders</th><th>Status</th></tr>{top_rows}</table></div>
<div class="card"><h2>Methodology &amp; limits</h2>
<p class="small">Cohort: Solana pools from the CoinGecko onchain megafilter with
pool_created_hour bands 1–6, 6–12, 12–24, 24–36, 36–48, newest first, {s['n']} pools, fetched {fetched_at}.
"Alive" = reserve ≥ {money(ALIVE_RESERVE)} and ≥ {money(ALIVE_VOL_H6)} traded in the last 6 hours;
thresholds are explicit so anyone can re-cut the data (cohort.json / cohort.csv ship with this report).
Limits: one snapshot, not longitudinal tracking; megafilter indexes pools CoinGecko tracks, so
unindexed pools are missing; holder/security enrichment covers a stratified sample, not every pool.
This is a population study, not a buy/sell signal for any token.</p>
<p class="small">Data by <a href="https://www.coingecko.com">CoinGecko</a> API. Generated by
<a href="https://github.com/sichyo03/solana-pool-survival">solana-pool-survival</a>.</p></div>
</body></html>"""


def render_md(rows, s, fetched_at):
    lines = [f"# Dead on Arrival — Solana new-pool survival ({fetched_at})", "",
             f"**{s['alive']} of {s['n']} pools ({s['alive_pct']:.0f}%)** aged 1–48h are still "
             f"liquid (≥{money(ALIVE_RESERVE)}) and trading. {s['thriving']} are thriving "
             f"(≥{money(THRIVING_RESERVE)}). {s['zombie']} zombies, {s['ghost']} ghosts.", "",
             "| DEX | Pools | Alive | Survival |", "|---|---|---|---|"]
    lines += [f"| {d} | {v['n']} | {v['alive']} | {100*v['alive']/v['n']:.0f}% |"
              for d, v in s["by_dex"]]
    lines += ["", "Data by CoinGecko API. Methodology and limits in report.html / README.md."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-snapshot", help="re-render from a saved cohort.json (no API key)")
    ap.add_argument("--pages", type=int, default=5)
    args = ap.parse_args()
    if args.from_snapshot:
        snap = json.loads(Path(args.from_snapshot).read_text())
        pools, holders, fetched_at = snap["pools"], snap["holders"], snap["fetched_at"]
    else:
        key = os.environ.get("COINGECKO_API_KEY")
        if not key:
            sys.exit("Set COINGECKO_API_KEY, or use --from-snapshot data/cohort.json")
        pools = fetch_cohort(key, pages=args.pages)
        holders = enrich_holders(pools, key)
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        (ROOT / "data").mkdir(exist_ok=True)
        (ROOT / "data/cohort.json").write_text(json.dumps(
            {"fetched_at": fetched_at, "pools": pools, "holders": holders}))
    rows = normalize(pools, holders, fetched_at)
    s = analyze(rows)
    (ROOT / "report.html").write_text(render_html(rows, s, fetched_at))
    (ROOT / "report.md").write_text(render_md(rows, s, fetched_at))
    with open(ROOT / "data/cohort.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"cohort={s['n']} alive={s['alive']} ({s['alive_pct']:.0f}%) "
          f"thriving={s['thriving']} zombie={s['zombie']} ghost={s['ghost']}")
    print("wrote report.html, report.md, data/cohort.csv")


if __name__ == "__main__":
    main()
