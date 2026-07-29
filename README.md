# ForbiddenInsight
### Forbidden Cheese Development

> An OSINT terminal for US public companies. Sourced facts only.
> Type a company. Get filings, news, and attention — dated and linked.

---

## ⚠️ Required Setup — Do This First

SEC EDGAR **requires** every user to identify themselves in requests (their fair-use policy — no key, just a name and email). The tool will not fetch filings until you set yours.

**You don't edit any files.** The first time you launch ForbiddenInsight, a setup dialog asks for your name and email:

- Enter your name and a valid email, then click **Save**.
- It's stored locally and reused on every launch — you'll never be asked again.
- Your details are sent **only** to SEC EDGAR, to identify you under their fair-use policy. Nothing else leaves your machine.

Need to change it later? Click the **⚙ Identity** button in the toolbar.

---

## What It Does

ForbiddenInsight pulls three free, no-API-key data sources **in parallel** for any US public company:

- **SEC EDGAR** — 8-K material-event filings (with press release extraction), 10-K annual and 10-Q quarterly reports
- **Google News** — 25 recent headlines with on-click article previews
- **Wikipedia** — article summary + 30-day pageview attention trend

Every fact is source-linked and date-stamped. The tool surfaces verifiable data; the reasoning is yours.

---

## Features

- **Company resolution with confidence scoring** — type a name (Walmart) or ticker (WMT); low-confidence matches show clickable "did you mean?" alternatives instead of silently guessing
- **Brand→parent aliases** — Google→Alphabet, Instagram→Meta, and friends
- **Parallel fetch** — filings, news, and attention load concurrently; fastest source shows first
- **8-K item-code translation** — raw codes like `5.02` render as "Officer / director change"
- **Press release extraction** — 8-K filings show the actual press release text in-app
- **Click-to-decode news URLs** — Google News redirects resolve to real source URLs on click
- **Save TXT** — Page mode (just what's on screen) or Headlines mode (all articles with previews)
- **Query cancellation** — starting a new dossier cleanly aborts the one in flight
- **FC splash + BGM** with volume slider
- Fully free data. No keys, no subscriptions, no paywalls.

---

## Dependencies

### Python packages
```
pip install edgartools googlenewsdecoder requests pygame opencv-python Pillow
```

| Package | Purpose |
|---|---|
| edgartools | SEC EDGAR filings (primary data source) |
| googlenewsdecoder | Decode Google News redirect URLs |
| requests | Wikipedia REST + Action APIs |
| pygame | BGM playback with volume control |
| opencv-python | Splash video decoding |
| Pillow | Logo rendering |

Or simply:
```
pip install -r requirements.txt
```

### SEC identity (required)

SEC EDGAR requires a name + email in the request header identifying who is making requests (fair-use policy). ForbiddenInsight prompts you for this on first launch and stores it locally — see [Required Setup](#️-required-setup--do-this-first) above. Change it anytime with the **⚙ Identity** button.

---

## Running

```powershell
python ForbiddenInsight.py
```

Recommended: use a virtual environment (`python -m venv .venv`) so the dependency set stays isolated.

---

## Usage

| Action | How |
|---|---|
| Build a dossier | Type a company name or ticker → press Enter or click **🔍 Build Dossier** |
| Read a filing | Filings tab → click any row → detail pane shows items + press release |
| Read news | News tab → click a headline → preview loads with real source URL |
| Check attention | Attention tab → 30-day Wikipedia pageview trend |
| Save what's on screen | Save mode: **Page** → 💾 Save TXT |
| Save all headlines | Save mode: **Headlines** → 💾 Save TXT (fetches all previews, ~10-15s) |
| Replay splash | Click the FC logo |
| Change SEC identity | Click **⚙ Identity** in the toolbar |

---

## Scope

**Covered:** ~6,000 US public companies that file with SEC EDGAR.

**Not covered (by design, for now):**
- Foreign companies (file 20-F / 6-K with home regulators — planned)
- Private companies (no SEC filings exist)
- Predictions or AI-generated narratives — this tool surfaces sourced facts only

---

## Project

**Developer:** Harlan "Bear" McGillem
**Studio:** Forbidden Cheese Development
**Portfolio:** [sites.google.com/view/forbidden-cheese](https://sites.google.com/view/forbidden-cheese)

---

*Built with Python + tkinter and free public data. No cloud. No keys. Just facts.*
