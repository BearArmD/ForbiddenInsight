# ForbiddenInsight v1.3 — Plan
*Forbidden Cheese Development*

This doc is both a project record and a chat-starter. Copy the **Chat Prompt** section into a new session to kick off v1.3 work.

---

## Where v1.2 landed

**Tool:** ForbiddenInsight — Python/tkinter OSINT terminal for US public companies.
**Status:** v1.2 shipped (date TBD).
**File:** `D:\Forbid_Files\ForbiddenInsight\ForbiddenInsight.py` (~2140 lines)
**Branding:** "FC" / Forbidden Cheese Development. SEC User-Agent: `The OCC forbiddencheese.devco@gmail.com`

### What v1.2 has
- Splash + BGM with volume slider (default 20%, max 40%)
- Pre-warm of edgartools session at startup (eliminates ~2.5s first-query tax)
- Parallel 8-K filings fetch (4 workers, ~3s for 10 filings)
- Wikipedia + News + Filings panes load concurrently; Wiki shows first
- Cancellation: new query aborts in-flight previous query cleanly
- Save modes: Page (single item) + Headlines (news with previews, ~10-11s)
- Confidence threshold: matches < 80% show clickable did-you-mean suggestions
- Enhanced no-match screen with concrete brand→parent and foreign-company examples
- 10-K / 10-Q detail placeholder with read-on-SEC pointer
- Splash audio headstart bumped to ~580ms to absorb cold-decode lag

### Known scope limits (out of v1.2, candidates for v1.3+)
- Foreign companies file 20-F / 6-K, not 8-K / 10-K / 10-Q — show as 0 filings
- Famous brands without their parent context — handled by "did you mean" but lookup is reactive, not proactive
- News article preview "junk filter" sometimes leaks nav blobs (CNBC observed)
- No way to discover what companies the tool covers without trying random tickers

---

## v1.3 — Concrete features

### 1. Custom icons (Bear's ask, highest visual polish)

Replace the generic Windows floppy-disk taskbar/desktop icon with a real FC icon.

**Workflow:**
- Generate or design a 256×256 PNG with transparent background — FC logo as a circular badge or stylized cheese-with-spyglass
- Convert to `.ico` (multi-resolution: 16/32/48/256) via Pillow:
  ```python
  from PIL import Image
  img = Image.open("icon_source.png")
  img.save("ForbiddenInsight.ico", format="ICO",
           sizes=[(16,16), (32,32), (48,48), (256,256)])
  ```
- Wire into tkinter:
  ```python
  root.iconbitmap("ForbiddenInsight.ico")
  ```
- Wire into PyInstaller build:
  ```bash
  pyinstaller --windowed --icon=ForbiddenInsight.ico ...
  ```
- Wire into Inno Setup shortcut (`IconFilename: {app}\ForbiddenInsight.ico`)

**Estimated effort:** 30–60 minutes once the source PNG exists. The hard part is the design, not the code. Bear may want to generate the icon via AI image gen and provide the PNG.

### 2. EDGAR company list dump button (Bear's ask)

Add a top-menu button: **"📋 List Covered Companies"**. Clicking it opens a save dialog and dumps a plaintext file like:

```
FORBIDDEN INSIGHT — SEC EDGAR COMPANY ROSTER
Pulled: 2026-05-11 12:34:56
=====================================================

AAPL    Apple Inc
MSFT    Microsoft Corp
GOOGL   Alphabet Inc — Class A
GOOG    Alphabet Inc — Class C
AMZN    Amazon.com Inc
TSLA    Tesla Inc
[...]

Total: 6,247 companies
```

**Implementation sketch:**
```python
from edgar import get_filings, get_company_tickers
def dump_company_list():
    tickers = get_company_tickers()  # edgartools has a helper for this
    with filedialog.asksaveasfilename(...) as path:
        # Write sorted ticker → name mapping
```

**Notes:** edgartools caches the ticker file locally, so first call downloads it (~1MB) and subsequent calls are instant. Add a status bar message during fetch.

**Estimated effort:** 1–2 hours including button styling and dialog wiring.

### 3. Clickable did-you-mean improvements (extending v1.2)

Right now clicking a suggestion auto-refills the company field with the ticker. Two enhancements:
- **Pre-load ticker on hover** — show "(MSFT — Microsoft Corp — 5,432 filings, top news source: CNBC)" preview on hover so user can decide without committing
- **History of recent queries** — small dropdown showing last 5 companies queried; click to retry without retyping

**Estimated effort:** 2 hours

### 4. News preview junk filter improvements

CNBC nav blob bug observed in v1.1: the preview sometimes leads with their navigation menu concatenated as one big paragraph (`LivestreamMenuMake ItselectUSAINTL...`).

**Fix:** add a heuristic in `_is_junk_paragraph`:
```python
# Nav blobs are space-starved compared to real prose
# Real text averages a space every 5-7 chars; nav blobs are 15+ chars/space
if len(text) > 80:
    spaces = text.count(' ')
    if spaces == 0 or (len(text) / spaces > 15):
        return True
```

Also add a guard against repeated capital-letter runs (`LivestreamMenu`, `SIGN INCreate`) which are CSS class names leaking through.

**Estimated effort:** 30 minutes + test on CNBC, NYT, WaPo, BBC.

### 5. Settings dialog (in place of hardcoded SEC identity)

Currently `SEC_IDENTITY = "The OCC forbiddencheese.devco@gmail.com"` is hardcoded. For multi-user release this needs to be a setting:

- Settings menu item → opens dialog
- User enters their name + email (SEC requires both for fair-use identification)
- Stored in `config` file alongside existing splash/audio paths
- Validated on first launch — refuses to fetch if missing

**Estimated effort:** 1–2 hours, similar pattern to ForbiddenReader's first-run wizard.

### 6. 10-K / 10-Q MD&A first paragraphs (lightweight 10-K extraction)

Currently 10-K/10-Q clicks show a placeholder. Bear approved staying that way for v1.2 but a lightweight win for v1.3:

- Use `filing_obj.markdown` or `filing_obj.text` from edgartools
- Locate the "Management's Discussion and Analysis" section (`re.search(r"item\s*7[a-c]?\b.*?management.s discussion", text, re.I)`)
- Extract the first 3–5 paragraphs
- Show in detail pane, prefixed with "MD&A Summary (excerpt)"

**Risk:** MD&A sections are huge (often 50+ pages) and structure varies by filer. The "first 3 paragraphs" heuristic might miss the actual narrative on some filings. Fallback: show whatever text the regex finds, plus a "full filing on SEC.gov" link.

**Estimated effort:** 3–4 hours including testing across 10+ companies.

---

## v1.4 / v1.5 territory (out of v1.3 scope)

### Foreign company support (20-F / 6-K)
Major scope expansion. SEC EDGAR does host foreign private issuer filings — they're just on different forms. Adding 20-F (annual) and 6-K (material events) fetching would unlock Sony, BP, Toyota, Nestlé, etc.

**Why not v1.3:** Touches `fetch_filings`, `ITEM_NAMES`, `show_filing_detail`, save formatters. Each new form has its own item-code semantics. Realistically a focused session of its own.

### Searchable company panel
Bear floated this. Idea: a left panel listing all 6,000+ SEC EDGAR companies with incremental search-as-you-type. User can browse, filter by sector, click to dossier.

**Why not v1.3:** Real UI feature — needs scrollable virtualized list, search index, possibly SQLite for fast filtering. Multi-session project.

### Cross-reference highlighting
When viewing a filing's press release, highlight related news articles in the News tab (those whose published date is within 7 days of the filing). Visual cue that this filing might be the cause of that news spike.

### Date-range filters
"Last 7 days", "Last 30 days", "Last 90 days", "This year" toggles for the News pane. Currently hardcoded to whatever GDELT default returns.

### Multi-format export
JSON (for LLM ingest with structure intact), Markdown (for paste-into-chat), HTML (for archival). Page mode already exports plain text; the data structure exists to support multiple formats trivially.

### Industry/sector badge under company name
SEC SIC codes map cleanly to human-readable industries ("4812 - Radiotelephone Communications" → "Telecom"). Add a small badge under the company header showing sector.

### Keyboard shortcuts
- `Ctrl+L` — focus company field
- `Ctrl+S` — Save TXT
- `Ctrl+1/2/3` — switch tab (Attention/Filings/News)
- `F5` — refresh current dossier

### Configurable cache TTL for filings index
Right now edgartools caches indefinitely on disk. Add a "refresh from SEC" button that forces a re-fetch — for users tracking a company actively across the day.

---

## Open splash question (carry-over from v1.2)

Bear reported ~250ms residual audio-ahead lag at end of v1.2. The v1.2 fix bumped prebuffer to 10 frames + 250ms sleep (~580ms total headstart). If that's still not enough at v1.3 start, options:

1. Bump explicit sleep to 0.35s (most direct)
2. Add a second pre-buffer pass during the 250ms sleep (decode more frames into memory)
3. Switch from `winsound` to `pygame.mixer` for splash audio (better sync control, since BGM already uses pygame)
4. Move splash audio start into the same `parent.update()` cycle as the first visible frame (tighter timing coupling)

Option 3 is the most architecturally clean — single audio engine throughout the app.

---

## Chat Prompt (paste this to start v1.3 session)

> Hey, picking up ForbiddenInsight at v1.3. The v1.2 file lives at `D:\Forbid_Files\ForbiddenInsight\ForbiddenInsight.py` (~2140 lines), project files attached. Tool is a Python/tkinter OSINT terminal for US public companies — pulls SEC filings (edgartools, 8-K/10-K/10-Q), Google News, and Wikipedia in parallel. v1.2 added cancellation, prefetch on Headlines save, BGM with volume slider, confidence threshold + did-you-mean suggestions, and pre-warming of edgartools session.
>
> Tasks queued for v1.3, roughly in priority order:
>
> **1. Custom icon** — replace the generic floppy-disk icon. I'll provide a 256×256 PNG; convert to multi-res `.ico`, wire into tkinter (`root.iconbitmap`), PyInstaller, and Inno Setup.
>
> **2. EDGAR company list dump** — top-menu button "📋 List Covered Companies" that exports the full ticker→name roster from edgartools as a sortable plaintext file.
>
> **3. News preview junk filter polish** — observed CNBC nav blob leak in v1.1. Add heuristics to `_is_junk_paragraph` for space-starved paragraphs (nav blobs) and CSS class leakage.
>
> **4. Settings dialog** — replace hardcoded `SEC_IDENTITY` with a user-configurable name/email pair stored in `config` and validated on first launch.
>
> **5. (Stretch) 10-K MD&A first-paragraph extraction** — lightweight content for 10-K/10-Q detail pane instead of the current placeholder.
>
> Full plan in `ForbiddenInsight_v1.3_PLAN.md`. Splash lag carry-over from v1.2 also documented there.

---

*End of plan. v1.3 estimated effort: one focused session for items 1–3, a second session if we tackle 4 + 5.*
