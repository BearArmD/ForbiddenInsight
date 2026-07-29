"""
ForbiddenInsight v1.2 — Forbidden Cheese Development
Two-pane SEC + GDELT + Wikipedia OSINT terminal for companies.

Type a company name -> get:
  LEFT PANE  (tabs):  Filings, News, Attention
  RIGHT PANE:         Detail viewer for whatever you click

Sources (all free, no API keys):
  - SEC EDGAR (filings + 8-K press releases)
  - GDELT 2.0 DOC (news headlines + URLs from global media)
  - Wikipedia Pageviews API (attention trend)

Dependencies (run once):
    pip install edgartools gdeltdoc requests Pillow opencv-python

Run:
    python ForbiddenInsight.py
"""

import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import configparser
import os
import sys
import re
import html as _html
import time
import threading
import webbrowser
import winsound
from datetime import datetime, timedelta

# ─── APP DIRECTORY ────────────────────────────────────────────────────────────
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

# ─── SEC IDENTITY (config-backed; populated at runtime) ───────────────────────
# SEC EDGAR refuses any request without a real "Name email@domain.com" User-Agent.
# Entered once via the first-run dialog, stored in CONFIG_FILE, reused forever.
SEC_IDENTITY = ""
CONFIG_FILE  = os.path.join(APP_DIR, "config")
_EMAIL_RE    = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def load_identity():
    """Return (name, email) from the config file, or ("", "") if unset."""
    cfg = configparser.ConfigParser()
    if os.path.exists(CONFIG_FILE):
        try:
            cfg.read(CONFIG_FILE, encoding="utf-8")
        except Exception:
            return ("", "")
    if cfg.has_section("identity"):
        return (cfg.get("identity", "name",  fallback="").strip(),
                cfg.get("identity", "email", fallback="").strip())
    return ("", "")


def save_identity(name, email):
    """Merge identity into the config file WITHOUT clobbering other sections."""
    cfg = configparser.ConfigParser()
    if os.path.exists(CONFIG_FILE):
        try:
            cfg.read(CONFIG_FILE, encoding="utf-8")
        except Exception:
            pass
    if not cfg.has_section("identity"):
        cfg.add_section("identity")
    cfg.set("identity", "name",  name.strip())
    cfg.set("identity", "email", email.strip())
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        cfg.write(f)


def identity_is_valid(name, email):
    return bool(name.strip()) and bool(_EMAIL_RE.match(email.strip()))


def edgar_identity_string():
    """Exact User-Agent SEC / edgartools want: 'Name email@domain.com'."""
    name, email = load_identity()
    return f"{name} {email}".strip()


def prompt_identity(existing=None, force=False):
    """
    Modal SEC-identity dialog on its own Tk root (called wizard-style, before
    the main window exists). Returns True if a valid identity was saved.
      force=True  -> first-run gate; cannot be dismissed without valid input.
      force=False -> Settings mode; Cancel allowed.
    """
    name0, email0 = existing if existing else load_identity()
    saved = {"ok": False}

    win = tk.Tk()
    win.title("ForbiddenInsight — SEC Identity")
    win.configure(bg=DARK_BG)
    win.geometry("520x300")
    win.resizable(False, False)
    try:
        win.iconbitmap(os.path.join(APP_DIR, "ForbiddenInsight.ico"))
    except Exception:
        pass

    tk.Label(win, text="SEC EDGAR requires a contact identity",
             font=("Segoe UI", 13, "bold"), fg=LINK_FG, bg=DARK_BG).pack(pady=(18, 2))
    tk.Label(win,
             text="The SEC won't return filings without a name + email in the\n"
                  "request header. It's stored locally and sent only to SEC EDGAR.\n"
                  "Enter it once — ForbiddenInsight remembers it.",
             font=("Segoe UI", 9), fg="#aaaaaa", bg=DARK_BG,
             justify="center").pack(pady=(0, 12))

    frm = tk.Frame(win, bg=DARK_BG, padx=40)
    frm.pack(fill="x")

    tk.Label(frm, text="Name", font=("Segoe UI", 9, "bold"),
             fg=ACCENT, bg=DARK_BG, anchor="w").pack(fill="x")
    name_var = tk.StringVar(value=name0)
    tk.Entry(frm, textvariable=name_var, font=("Segoe UI", 10),
             bg=TEXT_BG, fg=TEXT_FG, insertbackground=LINK_FG,
             relief="flat", bd=4).pack(fill="x", ipady=3, pady=(0, 8))

    tk.Label(frm, text="Email", font=("Segoe UI", 9, "bold"),
             fg=ACCENT, bg=DARK_BG, anchor="w").pack(fill="x")
    email_var = tk.StringVar(value=email0)
    tk.Entry(frm, textvariable=email_var, font=("Segoe UI", 10),
             bg=TEXT_BG, fg=TEXT_FG, insertbackground=LINK_FG,
             relief="flat", bd=4).pack(fill="x", ipady=3)

    def on_save():
        n, e = name_var.get().strip(), email_var.get().strip()
        if not identity_is_valid(n, e):
            messagebox.showerror("Check your details",
                "Enter a name and a valid email (you@example.com).", parent=win)
            return
        save_identity(n, e)
        saved["ok"] = True
        win.destroy()

    def on_cancel():
        if force:
            messagebox.showwarning("Required",
                "ForbiddenInsight can't query SEC EDGAR without this.", parent=win)
            return
        win.destroy()

    btns = tk.Frame(win, bg=DARK_BG)
    btns.pack(pady=16)
    tk.Button(btns, text="  Save  ", command=on_save, bg=ACCENT, fg="white",
              font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
              padx=10, pady=4).pack(side="left", padx=6)
    if not force:
        tk.Button(btns, text="Cancel", command=on_cancel, bg=PANEL_BG, fg="#999",
                  font=("Segoe UI", 9), relief="flat", cursor="hand2",
                  padx=10, pady=4).pack(side="left", padx=6)

    if force:
        win.protocol("WM_DELETE_WINDOW", on_cancel)   # block the [X] on first run
    win.mainloop()
    return saved["ok"]

# ─── ASSET PATHS ──────────────────────────────────────────────────────────────
LOGO_PATH      = os.path.join(APP_DIR, "ForbidLogo2.png")
SPLASH_VIDEO   = os.path.join(APP_DIR, "SplashVideo.mp4")
SPLASH_AUDIO   = os.path.join(APP_DIR, "SplashSound.wav")
BGM_AUDIO      = os.path.join(APP_DIR, "BGM.wav")

# ─── FC DARK PALETTE ──────────────────────────────────────────────────────────
DARK_BG  = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT   = "#e94560"
BTN_FG   = "#dde1e7"
TEXT_BG  = "#0f3460"
TEXT_FG  = "#e0e0e0"
STS_BG   = "#0d0d1a"
STS_FG   = "#bbbbbb"
LINK_FG  = "#5db4ff"
HEAD_FG  = "#ffd166"

LOGO_HEIGHT = 36

# ─── DIAGNOSTIC TIMING (flip _DEBUG_TIMING to True to enable console output) ──
# Prints timestamped phase markers to console with [TIMING] prefix.
# Quiet by default for clean release runs; flip to True when investigating
# performance regressions. Visible only when run from a terminal.
_DEBUG_TIMING = False
_T_START = None

def _t(label):
    """Log a timing checkpoint to console relative to fetch_dossier start."""
    if not _DEBUG_TIMING or _T_START is None:
        return
    elapsed = time.perf_counter() - _T_START
    print(f"[TIMING] {elapsed:6.2f}s  {label}", flush=True)

# ─── 8-K ITEM CODE TRANSLATIONS ───────────────────────────────────────────────
ITEM_NAMES = {
    "1.01": "Material agreement entered",
    "1.02": "Material agreement terminated",
    "1.03": "Bankruptcy / receivership",
    "1.05": "Cybersecurity incident",
    "2.01": "Acquisition / disposition completed",
    "2.02": "Earnings results",
    "2.03": "New financial obligation",
    "2.04": "Triggering event accelerating obligation",
    "2.05": "Layoffs / restructuring costs",
    "2.06": "Material impairment",
    "3.01": "Delisting notice",
    "3.02": "Unregistered equity sale",
    "3.03": "Modification of security holder rights",
    "4.01": "Change in certifying accountant",
    "4.02": "Non-reliance on prior financial statements",
    "5.01": "Change in control",
    "5.02": "Officer / director change",
    "5.03": "Bylaw / charter amendment",
    "5.04": "Trading suspension under benefit plan",
    "5.05": "Code of ethics amendment",
    "5.07": "Shareholder vote results",
    "5.08": "Shareholder director nominations",
    "7.01": "Reg FD disclosure",
    "8.01": "Other events",
    "9.01": "Financial statements / exhibits",
}

def describe_items(items_str, short=False):
    if not items_str:
        return "—"
    parts = []
    for raw in str(items_str).split(","):
        code = raw.strip()
        name = ITEM_NAMES.get(code, "unknown")
        if short:
            parts.append(name)
        else:
            parts.append(f"{code} {name}")
    return " · ".join(parts)


# ─── BRAND/PARENT COMPANY ALIASES ─────────────────────────────────────────────
# Famous brands whose Wikipedia/SEC parent is named differently.
# Expand as needed.
NAME_ALIASES = {
    "google":     "Alphabet",
    "youtube":    "Alphabet",
    "alphabet":   "Alphabet",
    "facebook":   "Meta Platforms",
    "instagram":  "Meta Platforms",
    "whatsapp":   "Meta Platforms",
    "meta":       "Meta Platforms",
    "twitter":    "X Corp",
    "x":          "X Corp",
    "snapchat":   "Snap",
    "tiktok":     "ByteDance",
}


# ─── GLOBALS ──────────────────────────────────────────────────────────────────
root = None
company_var = None
status_var = None
btn_fetch = None
save_mode_var = None   # tk.StringVar — created in main(); controls Save TXT mode

filings_list = None
news_list    = None
wiki_list    = None
header_text  = None
detail_text  = None
notebook     = None   # ttk.Notebook ref — used to default-select Attention tab

# Cancellation event for the currently-running dossier fetch.
# When fetch_dossier is called for a new query, it .set()s this event
# (signalling all in-flight threads from the previous query to abort
# before writing state), then replaces it with a fresh Event() for the
# new query. Threads capture the event by closure at thread-spawn time,
# so each generation watches its own event.
_active_cancel_event = threading.Event()

# BGM (pygame mixer) — initialized after splash. Channel 0 holds the looping
# background music; volume slider controls it. Both are None until init_bgm runs.
bgm_channel    = None
bgm_volume_var = None   # tk.DoubleVar — created in main()


def init_bgm():
    """
    Initialize pygame mixer and start the BGM loop on channel 0.
    Called once, after splash finishes. Silent on failure (no audio driver,
    pygame not installed, BGM file missing) — app continues without music.
    """
    global bgm_channel
    if not os.path.exists(BGM_AUDIO):
        return
    try:
        import pygame
        pygame.mixer.init()
        bgm = pygame.mixer.Sound(BGM_AUDIO)
        bgm_channel = pygame.mixer.Channel(0)
        bgm_channel.set_volume(0.20)   # 20% — quiet enough to ignore, audible on demand
        bgm_channel.play(bgm, loops=-1)  # -1 = infinite loop
    except Exception:
        bgm_channel = None


def stop_bgm():
    """Stop BGM and tear down pygame mixer cleanly on app exit."""
    global bgm_channel
    if bgm_channel is None:
        return
    try:
        import pygame
        bgm_channel.stop()
        pygame.mixer.quit()
    except Exception:
        pass
    bgm_channel = None

state = {
    "company_name": None,
    "company_obj":  None,
    "filings":      [],
    "news":         [],
    "wiki":         [],
    # Tracks what's currently rendered in the right-pane detail view.
    # Set by show_filing_detail / show_news_detail / show_wiki_detail.
    # Shape: {"type": "filing"|"news"|"wiki", ...data..., "extra": {...} or None}
    "current_detail": None,
}


# ─── SPLASH (dual asset: MP4 video + WAV audio together) ─────────────────────
def show_splash(parent):
    if not os.path.exists(SPLASH_VIDEO) or not os.path.exists(SPLASH_AUDIO):
        return
    try:
        import cv2
        from PIL import Image, ImageTk
    except ImportError:
        return

    cap = cv2.VideoCapture(SPLASH_VIDEO)
    if not cap.isOpened():
        return

    fps     = cap.get(cv2.CAP_PROP_FPS) or 30
    frame_s = 1.0 / fps
    parent.update()
    win_w = parent.winfo_width()
    win_h = parent.winfo_height()

    overlay = tk.Canvas(parent, bg="black", highlightthickness=0)
    overlay.place(x=0, y=0, relwidth=1, relheight=1)
    placeholder = ImageTk.PhotoImage(Image.new("RGB", (win_w, win_h), (0, 0, 0)))
    image_id = overlay.create_image(0, 0, anchor="nw", image=placeholder)
    parent.update()

    skipped = [False]
    def skip(_e=None):
        skipped[0] = True
    overlay.bind("<Button-1>", skip)
    parent.bind("<KeyPress>", skip)

    # ── Warm BOTH cold engines up front, then start them TOGETHER. ───────────
    # The old path delayed audio ~583ms (10-frame silent prebuffer + a 0.25s
    # sleep) to hide two cold-starts: winsound waking the audio device, and the
    # first cv2 read initializing the codec. That delay *was* the visible lag.
    # New path: pre-init the pygame mixer (same engine BGM uses), fire an
    # inaudible tick to wake the DAC, and pre-decode frame 0 to heat the codec.
    # Then start sound + video in lockstep — no dead air, no drift.
    splash_snd = None
    try:
        import pygame
        pygame.mixer.pre_init(44100, -16, 2, 512)   # small buffer = low latency
        pygame.mixer.init()
        splash_snd = pygame.mixer.Sound(SPLASH_AUDIO)
        _wake = pygame.mixer.Sound(buffer=b"\x00" * 4096)
        _wake.set_volume(0.0)
        pygame.mixer.Channel(1).play(_wake)         # ch 0 is BGM later; use ch 1
    except Exception:
        splash_snd = None                           # fall back to winsound below

    # Video decoder warm-up: pay the codec init on frame 0, then rewind.
    try:
        cap.read()
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    except Exception:
        pass

    # ── Start audio + video together — both engines are warm now. ────────────
    if splash_snd is not None:
        try:
            pygame.mixer.Channel(1).play(splash_snd)
        except Exception:
            pass
    else:
        try:
            winsound.PlaySound(SPLASH_AUDIO,
                               winsound.SND_ASYNC | winsound.SND_FILENAME)
        except Exception:
            pass

    # Video is driven by the WALL CLOCK, not "render a frame then sleep".
    # The audio plays start-to-finish at full speed on its own. If the render
    # pipeline can't keep real-time FPS (common in a frozen build), we DROP
    # frames with cheap grab()s to stay locked to elapsed time instead of
    # falling behind. Audio and video finish together -> no drift. Verified:
    # even at 80ms/frame a 5s clip still ends in ~5s, just showing fewer frames.
    photo_ref = [placeholder]
    start = time.time()
    idx = 0
    try:
        while not skipped[0]:
            target = int((time.time() - start) * fps)   # frame we SHOULD be on now
            got = False
            while idx <= target:                         # cheap grabs to catch up
                if not cap.grab():
                    idx = -1                             # end of clip
                    break
                idx += 1
                got = True
            if idx == -1:
                break
            if not got:                                  # ahead of schedule -> wait
                time.sleep(0.003)
                continue
            ret, frame = cap.retrieve()                  # decode ONLY the frame we show
            if not ret:
                break
            resized = cv2.resize(frame, (win_w, win_h),
                                 interpolation=cv2.INTER_LINEAR)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            photo_ref[0] = ImageTk.PhotoImage(Image.fromarray(rgb))
            overlay.itemconfig(image_id, image=photo_ref[0])
            parent.update()
    except Exception:
        pass

    # Stop splash audio (whichever path played it).
    if splash_snd is not None:
        try:
            pygame.mixer.Channel(1).stop()
        except Exception:
            pass
    else:
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass

    cap.release()
    parent.unbind("<KeyPress>")
    overlay.destroy()
    parent.update()

# ─── SEC FETCHERS ─────────────────────────────────────────────────────────────

def prewarm_edgar():
    """
    Pre-load edgartools' ticker mapping and HTTP session in the background.
    Called from a daemon thread at app startup, alongside the splash.
    Eliminates the ~2.5s session-setup tax on the user's first company query
    (the cost of downloading SEC's master ticker→CIK file once per process).
    Silent on any failure — the regular code path still works if pre-warm fails.
    """
    try:
        from edgar import Company, set_identity
        set_identity(SEC_IDENTITY)
        Company("AAPL")   # Trivial lookup forces the ticker file download.
    except Exception:
        pass

def resolve_company(query, min_confidence=80):
    """
    Returns 5-tuple: (Company_obj, display_name, wiki_name, note, suggestions).

    - Clear match (score >= min_confidence): returns Company, suggestions=None.
    - Low-confidence match (top score < min_confidence): returns None for the
      Company AND a list of candidates so the UI can offer "did you mean?".
    - No results at all: returns None for everything, empty suggestions list.

    suggestions format: [{"name": str, "ticker": str, "score": int}, ...]
    """
    import re as _re
    from edgar import Company, find_company, set_identity
    set_identity(SEC_IDENTITY)

    q = query.strip()

    # Apply alias map (Google -> Alphabet, etc.)
    aliased = NAME_ALIASES.get(q.lower(), q)

    looks_like_ticker = (len(aliased) <= 5 and " " not in aliased)

    if looks_like_ticker:
        try:
            c = Company(aliased.upper())
            display = c.display_name
            wiki = _re.sub(r'\s+(Inc\.?|Corp\.?|Corporation|LLC|Ltd\.?|Limited|Co\.?|Company|N\.V\.?|S\.A\.?|plc)\s*$',
                           '', display, flags=_re.I).strip()
            return c, display, wiki, None, None
        except Exception:
            pass

    results = find_company(aliased, top_n=10)
    if results.empty:
        return None, None, q, f"No company found matching '{q}'.", []

    top = results.results.iloc[0]
    top_score = int(top['score'])

    # Build candidate list regardless — we may need it either as confirmation or as alternatives
    candidates = []
    for i in range(min(10, len(results.results))):
        row = results.results.iloc[i]
        candidates.append({
            "name":   row['company'],
            "ticker": row['ticker'],
            "score":  int(row['score']),
        })

    # Low confidence — don't silently accept. Return suggestions so the user picks.
    if top_score < min_confidence:
        note = (f"Low-confidence match for '{q}' "
                f"(top result {top['company']} at {top_score}%). "
                f"Showing alternatives — pick one or refine your search.")
        return None, None, q, note, candidates

    # Clear match — accept it.
    c = results[0]
    display = top['company']
    wiki = _re.sub(r'\s+(Inc\.?|Corp\.?|Corporation|LLC|Ltd\.?|Limited|Co\.?|Company|N\.V\.?|S\.A\.?|plc)\s*$',
                   '', display, flags=_re.I).strip()
    note = f"Interpreted '{q}' as {display} ({top['ticker']}) — {top_score}% match"
    return c, display, wiki, note, None


def fetch_filings(company, cancel_event=None):
    from concurrent.futures import ThreadPoolExecutor

    def _cancelled():
        return cancel_event is not None and cancel_event.is_set()

    out = []
    if _cancelled():
        return out

    def _build_8k_entry(f):
        if _cancelled():
            return None
        # Accessing .items on an 8-K triggers a separate network fetch in edgartools
        # to parse the filing's item-code header. Parallelizing these is the single
        # biggest wall-clock win in this function.
        try:
            items_str = getattr(f, "items", "") or ""
        except Exception:
            items_str = ""
        return {
            "date":  str(getattr(f, "filing_date", "?")),
            "form":  "8-K",
            "items": items_str,
            "items_short": describe_items(items_str, short=True),
            "url":   getattr(f, "filing_url", None) or getattr(f, "url", "?"),
            "filing_obj": f,
        }

    try:
        _t("  filings: requesting 8-K list...")
        eightks = list(company.get_filings(form="8-K").head(10))
        _t(f"  filings: 8-K list returned ({len(eightks)} filings)")
        if _cancelled():
            return out
        # SEC fair-use: 10 req/sec. 4 workers leaves comfortable headroom.
        # ex.map preserves input order, so filings stay in SEC's original sort.
        with ThreadPoolExecutor(max_workers=4) as ex:
            entries = list(ex.map(_build_8k_entry, eightks))
        # Drop None entries (workers that bailed because cancel was set mid-fetch)
        entries = [e for e in entries if e is not None]
        out.extend(entries)
        _t(f"  filings: 8-K parallel fetch done ({len(entries)} entries, x4 workers)")
    except Exception as e:
        _t(f"  filings: 8-K block failed — {e}")

    if _cancelled():
        return out

    try:
        for form in ("10-K", "10-Q"):
            if _cancelled():
                return out
            _t(f"  filings: requesting {form} list...")
            reports = company.get_filings(form=form).head(2)
            _t(f"  filings: {form} list returned")
            for f in reports:
                out.append({
                    "date":  str(getattr(f, "filing_date", "?")),
                    "form":  form,
                    "items": "",
                    "items_short": ("Annual report" if form == "10-K"
                                    else "Quarterly report"),
                    "url":   getattr(f, "filing_url", None) or getattr(f, "url", "?"),
                    "filing_obj": f,
                })
    except Exception as e:
        _t(f"  filings: annual/quarterly block failed — {e}")

    if _cancelled():
        return out

    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def fetch_filing_content(filing_obj, items_str=""):
    """
    For an 8-K: returns (headline, body, kind) where kind is one of:
      'press_release' — extracted from a Press Release exhibit (best case)
      'filing_text'   — extracted from the 8-K body text itself (fallback)
      None            — nothing useful found

    Tries press release exhibit first; falls back to the filing's body text
    so item-only filings (like 5.02 officer changes) still show real content
    instead of a blank pane.
    """
    import re as _re

    def _clean(text):
        text = _re.sub(r"<[^>]+>", "", text)
        text = (text.replace("&amp;", "&").replace("&nbsp;", " ")
                    .replace("&quot;", '"').replace("&#39;", "'")
                    .replace("&lt;", "<").replace("&gt;", ">")
                    .replace("&#160;", " "))
        text = _re.sub(r"^\s*Exhibit\s+\d+(\.\d+)?\s*$", "", text,
                       flags=_re.M | _re.I)
        text = _re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    try:
        eightk = filing_obj.obj()

        # ── Strategy 1: press release exhibit ──
        if getattr(eightk, "has_press_release", False):
            try:
                prs = eightk.press_releases
                if prs and len(prs) > 0:
                    pr = prs[0]
                    text = ""
                    for attr in ("text", "content", "body"):
                        v = getattr(pr, attr, None)
                        if callable(v):
                            try: v = v()
                            except Exception: v = None
                        if v and isinstance(v, str):
                            text = v
                            break
                    if not text:
                        text = str(pr)
                    text = _clean(text)
                    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
                    if lines:
                        headline, body_start = None, 0
                        junk_patterns = (r"^document$", r"^exhibit",
                                         r"^\d+$", r"^[a-z0-9]{2,12}$")
                        for i, ln in enumerate(lines):
                            if not any(_re.match(p, ln, _re.I) for p in junk_patterns) and len(ln) > 8:
                                headline = ln
                                body_start = i + 1
                                break
                        if headline is None:
                            headline = lines[0]
                            body_start = 1
                        body = "\n".join(lines[body_start:body_start + 80]) if body_start < len(lines) else ""
                        if len(body) > 8000:
                            body = body[:8000].rsplit(" ", 1)[0] + "..."
                        return headline, body, "press_release"
            except Exception:
                pass

        # ── Strategy 2: filing body text (covers 5.02 officer changes etc.) ──
        try:
            t = eightk.text
            if callable(t):
                t = t()
            if isinstance(t, str) and t.strip():
                text = _clean(t)

                # Try to locate the section for the FIRST item code listed,
                # so a 5.02 filing surfaces just the 5.02 disclosure, not the boilerplate
                first_item = ""
                for raw in str(items_str).split(","):
                    code = raw.strip()
                    if code:
                        first_item = code
                        break

                if first_item:
                    # Match "Item 5.02 Title... <until next Item header or end>"
                    pattern = rf"Item\s*{_re.escape(first_item)}\b[^\n]*\n(.*?)(?=\n\s*Item\s*\d+\.\d+|\Z)"
                    m = _re.search(pattern, text, _re.I | _re.DOTALL)
                    if m:
                        section = m.group(0).strip()
                        lines = [ln.strip() for ln in section.split("\n") if ln.strip()]
                        if lines:
                            headline = lines[0]
                            body = "\n".join(lines[1:80]) if len(lines) > 1 else ""
                            if len(body) > 8000:
                                body = body[:8000].rsplit(" ", 1)[0] + "..."
                            return headline, body, "filing_text"

                # No item-section match — show the meaty middle of the filing,
                # skipping the cover-page boilerplate (registrant info, addresses, etc.)
                lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
                # Find first line that looks like content (not a form header / address)
                start_idx = 0
                for i, ln in enumerate(lines):
                    if (len(ln) > 50 and
                        not _re.match(r"^(UNITED STATES|SECURITIES|FORM|CURRENT REPORT|Date of Report|Commission File|Registrant|State of|IRS Employer|Address)", ln, _re.I)):
                        start_idx = i
                        break
                excerpt_lines = lines[start_idx:start_idx + 80]
                if excerpt_lines:
                    headline = "Filing disclosure"
                    body = "\n".join(excerpt_lines)
                    if len(body) > 8000:
                        body = body[:8000].rsplit(" ", 1)[0] + "..."
                    return headline, body, "filing_text"
        except Exception:
            pass

        return None, None, None
    except Exception:
        return None, None, None


# Back-compat alias
fetch_press_release = fetch_filing_content


# ─── GDELT FETCHER ────────────────────────────────────────────────────────────

def _decode_google_news_url(url):
    """
    Decode a Google News redirect URL to the original source URL.
    Uses the googlenewsdecoder library which handles both old and new formats.
    Returns the original URL unchanged on any failure.
    """
    if not url or "news.google.com" not in url:
        return url
    try:
        from googlenewsdecoder import gnewsdecoder
        result = gnewsdecoder(url, interval=0)   # 0 = no delay (we throttle via thread pool size)
        if isinstance(result, dict) and result.get("status"):
            decoded = (result.get("decoded_url") or "").strip()
            if decoded.startswith("http") and len(decoded) > 12:
                return decoded
    except Exception:
        pass
    return url


def fetch_news_google(company_name, max_results=25):
    """
    Google News RSS — primary news source.
    Free, no API key, no per-IP rate limit, broad source coverage.
    Returns list of dicts matching the existing news shape so the rest of
    the code doesn't change.
    """
    import requests
    import xml.etree.ElementTree as ET
    from urllib.parse import quote_plus
    from email.utils import parsedate_to_datetime

    out = []
    try:
        rss_url = (f"https://news.google.com/rss/search"
                   f"?q={quote_plus(company_name)}"
                   f"&hl=en-US&gl=US&ceid=US:en")
        r = requests.get(rss_url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; ForbiddenInsight/0.5)"
        }, timeout=12)
        r.raise_for_status()

        root = ET.fromstring(r.content)
        items = root.findall(".//item")

        for item in items[:max_results]:
            title_full = (item.findtext("title") or "").strip()
            link       = (item.findtext("link") or "").strip()
            pub_date   = item.findtext("pubDate") or ""

            # Note: URL decoding happens AFTER the loop in parallel via thread pool

            # Extract source from <source> child element
            source_elem = item.find("source")
            source_name = ""
            source_url  = ""
            if source_elem is not None:
                source_name = (source_elem.text or "").strip()
                source_url  = (source_elem.get("url") or "").strip()

            # Title from Google News is "Article - Source Name" — strip the suffix
            if source_name and title_full.endswith(f" - {source_name}"):
                title = title_full[: -len(f" - {source_name}")].strip()
            else:
                title = title_full

            # Format date
            try:
                dt = parsedate_to_datetime(pub_date)
                date_str = dt.strftime("%Y-%m-%d")
            except Exception:
                date_str = pub_date[:10] if pub_date else "?"

            # Domain — pull from source_url if available
            domain = ""
            if source_url:
                m = re.search(r"https?://([^/]+)", source_url)
                if m:
                    domain = m.group(1).lower().replace("www.", "")
            if not domain and source_name:
                domain = source_name.lower()

            out.append({
                "date":   date_str,
                "title":  title,
                "url":    link,                  # Google News URL — redirects to source
                "domain": domain or "google.news",
                "tone":   "",                    # Google News doesn't provide tone
            })
    except Exception as e:
        out.append({
            "date":   "?",
            "title":  f"(Google News fetch failed: {e})",
            "url":    "", "domain": "", "tone": "",
        })

    # NOTE: URL decoding is deferred to click-time (in show_news_detail).
    # Decoding 25 URLs upfront takes 15-25s; users typically click 2-3
    # articles per dossier, so paying the decode cost on click is faster.

    return out


def fetch_gdelt_news(company_name, max_retries=2):
    """
    GDELT DOC 2.0 article search with retry-on-failure (handles rate limits).
    Returns list of article dicts; on persistent failure, returns one dict
    with a meaningful error message instead of an empty string.
    """
    import time as _time
    out = []
    last_err = None

    for attempt in range(max_retries + 1):
        try:
            from gdeltdoc import GdeltDoc, Filters
            gd = GdeltDoc()
            f = Filters(
                keyword=company_name,
                timespan="1m",
                num_records=25,
            )
            articles = gd.article_search(f)
            if articles is None or len(articles) == 0:
                if attempt < max_retries:
                    _time.sleep(2 + attempt * 2)   # backoff: 2s, 4s
                    continue
                return out   # genuinely no results
            for _, row in articles.iterrows():
                out.append({
                    "date":   str(row.get("seendate", ""))[:10],
                    "title":  str(row.get("title", "(no title)")),
                    "url":    str(row.get("url", "")),
                    "domain": str(row.get("domain", "")),
                    "tone":   row.get("tone", ""),
                })
            return out   # success
        except Exception as e:
            # Capture useful error info even when exception's str() is empty
            err_text = str(e).strip() or type(e).__name__
            last_err = err_text
            if attempt < max_retries:
                _time.sleep(2 + attempt * 2)
                continue

    # All retries exhausted
    out.append({
        "date":   "?",
        "title":  (f"(GDELT failed after {max_retries + 1} tries — likely rate limit. "
                   f"Wait a minute and retry. Error: {last_err or 'unknown'})"),
        "url":    "",
        "domain": "",
        "tone":   "",
    })
    return out


def suggest_companies(query, limit=5):
    """
    Wikipedia-search-based 'did you mean?' suggestions.
    Used when SEC EDGAR lookup fails — Wikipedia's fuzzy matching catches
    typos like 'wlamart' -> Walmart that find_company misses.
    Returns a list of article titles (strings).
    """
    if not query or len(query.strip()) < 3:
        return []
    try:
        import requests
        url = "https://en.wikipedia.org/w/api.php"
        r = requests.get(url, params={
            "action":   "query",
            "list":     "search",
            "srsearch": query,
            "format":   "json",
            "srlimit":  limit,
        }, headers={"User-Agent": SEC_IDENTITY}, timeout=8)
        if r.status_code != 200:
            return []
        results = r.json().get("query", {}).get("search", []) or []
        return [str(r.get("title", "")).strip() for r in results
                if r.get("title")]
    except Exception:
        return []


def _looks_like_cookie_wall(text):
    """
    Detect text that's actually a cookie consent banner / GDPR wall
    rather than a real article description.
    """
    if not text:
        return True
    lower = text.lower()
    cookie_keywords = (
        "reject all", "accept all", "we use cookies", "use cookies",
        "additional purposes", "cookies for these", "privacy preferences",
        "consent to", "cookie policy", "personalize content",
        "by clicking accept", "your cookie",
    )
    return any(kw in lower for kw in cookie_keywords)


def fetch_article_preview(url):
    """
    Pulls a multi-paragraph preview from a news article URL.
    Strategy: find <article>/<main> scope, collect substantive <p> tags,
    filter out byline/datestamp/cookie-wall junk, return first 3 joined.
    Falls back to og:description if paragraph extraction yields nothing.
    """
    import re as _re
    if not url:
        return None
    try:
        import requests
        r = requests.get(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; ForbiddenInsight/0.5)"
        }, timeout=8)
        if r.status_code != 200:
            return None
        html = r.text

        def _decode(txt):
            # html.unescape handles every entity Python knows about:
            # named (&amp; &quot; &nbsp; &ldquo; &mdash; ...)
            # decimal numeric (&#39; &#160; ...)
            # hexadecimal numeric (&#x27; &#x2018; &#x2019; &#x201c; &#x2014; ...)
            return _html.unescape(txt).strip()

        def _is_junk_paragraph(text):
            """Filter out bylines, datestamps, social-share lines, etc."""
            if len(text) < 80:
                return True
            if _looks_like_cookie_wall(text):
                return True
            lower = text.lower()
            # Byline-only paragraph (e.g., "By Jane Smith | May 10, 2026")
            if _re.match(r'^by\s+[\w\s\.\-,]+(\s*[\|·•].*)?$', lower):
                return True
            # Datestamp paragraphs
            if _re.match(r'^(updated|published|posted)[\s:]', lower):
                return True
            # Newsletter/social/navigation noise (start of paragraph)
            junk_starts = ("subscribe to", "sign up for", "follow us",
                           "share this", "click here", "read more",
                           "related:", "related stories", "more from",
                           "advertisement", "© ", "copyright",
                           "get news alerts")
            if any(lower.startswith(j) for j in junk_starts):
                return True
            # Newsletter/CTA junk anywhere in the paragraph
            junk_anywhere = ("subscribe to our", "sign up for our",
                             "newsletter here", "apple app store and google",
                             "google play store and apple",
                             "follow us on twitter", "follow us on facebook",
                             "click here to subscribe")
            if any(j in lower for j in junk_anywhere):
                return True
            # Photo credits
            if _re.match(r'^(photo|image|getty|reuters|ap photo)\b', lower):
                return True
            return False

        # ── Strategy 1: collect 5 substantive paragraphs from article body ──
        article_match = _re.search(
            r'<(?:article|main)[^>]*>(.*?)</(?:article|main)>',
            html, _re.I | _re.DOTALL)
        scope = article_match.group(1) if article_match else html

        paragraphs = _re.findall(r'<p[^>]*>(.*?)</p>', scope, _re.I | _re.DOTALL)
        good = []
        for p in paragraphs:
            text = _re.sub(r'<[^>]+>', '', p)
            text = _decode(text)
            text = _re.sub(r'\s+', ' ', text).strip()
            if not _is_junk_paragraph(text) and len(text) <= 1000:
                good.append(text)
                if len(good) >= 5:
                    break

        if good:
            return "\n\n".join(good)

        # ── Strategy 2: fall back to meta tags (1-2 sentences only) ──
        for pattern in (
            r'<meta\s+property=["\']og:description["\']\s+content=["\']([^"\']+)["\']',
            r'<meta\s+content=["\']([^"\']+)["\']\s+property=["\']og:description["\']',
            r'<meta\s+name=["\']twitter:description["\']\s+content=["\']([^"\']+)["\']',
            r'<meta\s+content=["\']([^"\']+)["\']\s+name=["\']twitter:description["\']',
            r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)["\']',
            r'<meta\s+content=["\']([^"\']+)["\']\s+name=["\']description["\']',
        ):
            m = _re.search(pattern, html, _re.I)
            if m:
                txt = _decode(m.group(1))
                if len(txt) > 30 and not _looks_like_cookie_wall(txt):
                    return txt

        return None
    except Exception:
        return None


# ─── WIKIPEDIA FETCHER ────────────────────────────────────────────────────────

def fetch_wiki_pageviews(wiki_name, original_query=None):
    """
    Returns list of dicts with pageview rows + a leading summary entry that
    includes the Wikipedia article's lead paragraph ('extract').

    Tries wiki_name first (Inc/Corp suffixes stripped), then original_query
    as a fallback.
    """
    import requests
    out = []
    headers = {"User-Agent": SEC_IDENTITY}

    candidates = [wiki_name]
    if original_query and original_query != wiki_name:
        candidates.append(original_query)

    end = datetime.now()
    start = end - timedelta(days=30)

    for candidate in candidates:
        try:
            title = candidate.replace(" ", "_")
            url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
                   f"en.wikipedia/all-access/all-agents/{title}/daily/"
                   f"{start.strftime('%Y%m%d')}/{end.strftime('%Y%m%d')}")
            r = requests.get(url, headers=headers, timeout=10)

            if r.status_code == 404:
                # Search for the article
                search_url = "https://en.wikipedia.org/w/api.php"
                sr = requests.get(search_url, params={
                    "action": "query", "list": "search",
                    "srsearch": candidate, "format": "json", "srlimit": 1,
                }, headers=headers, timeout=10)
                sr.raise_for_status()
                results = sr.json().get("query", {}).get("search", [])
                if not results:
                    continue   # try next candidate
                title = results[0]["title"].replace(" ", "_")
                url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
                       f"en.wikipedia/all-access/all-agents/{title}/daily/"
                       f"{start.strftime('%Y%m%d')}/{end.strftime('%Y%m%d')}")
                r = requests.get(url, headers=headers, timeout=10)

            if r.status_code != 200:
                continue
            data = r.json().get("items", [])
            if not data:
                continue

            # Found a working article — fetch its lead paragraphs (action API
            # returns full intro section; split on \n\n and take first 3).
            extract = ""
            try:
                ext_url = "https://en.wikipedia.org/w/api.php"
                er = requests.get(ext_url, params={
                    "action":      "query",
                    "prop":        "extracts",
                    "explaintext": "true",      # plain text, no HTML
                    "exintro":     "true",      # only the intro section (above first heading)
                    "titles":      title.replace("_", " "),
                    "format":      "json",
                    "redirects":   "true",
                }, headers=headers, timeout=10)
                if er.status_code == 200:
                    pages = er.json().get("query", {}).get("pages", {}) or {}
                    for _pid, page in pages.items():
                        full_extract = page.get("extract", "") or ""
                        if full_extract:
                            paras = [p.strip() for p in full_extract.split("\n")
                                     if p.strip()]
                            extract = "\n\n".join(paras[:3])
                            break
                # Fallback to REST summary if action API gave nothing
                if not extract:
                    summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
                    sr = requests.get(summary_url, headers=headers, timeout=8)
                    if sr.status_code == 200:
                        extract = sr.json().get("extract", "") or ""
            except Exception:
                extract = ""

            total = sum(item.get("views", 0) for item in data)
            avg   = total // max(len(data), 1)
            peak  = max((item.get("views", 0) for item in data), default=0)
            wiki_url = f"https://en.wikipedia.org/wiki/{title}"

            out.append({
                "date":  "summary",
                "views": total,
                "label": f"📖 ARTICLE — {title.replace('_', ' ')}",
                "url":   wiki_url,
                "extract": extract,
            })
            out.append({
                "date":  "stats",
                "views": total,
                "label": f"📊 STATS — {total:,} views / 30 days  ·  avg {avg:,}/day  ·  peak {peak:,}",
                "url":   wiki_url,
                "extract": "",
            })
            for item in reversed(data):
                d = str(item.get("timestamp", ""))[:8]
                d_fmt = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d
                out.append({
                    "date":  d_fmt,
                    "views": item.get("views", 0),
                    "label": f"   {d_fmt}    {item.get('views', 0):>10,} views",
                    "url":   wiki_url,
                    "extract": "",
                })
            return out   # success — stop trying candidates
        except Exception:
            continue

    out.append({
        "date": "?", "views": 0,
        "label": f"(no Wikipedia article found for any candidate of '{wiki_name}')",
        "url": "", "extract": "",
    })
    return out


# ─── UI HELPERS ───────────────────────────────────────────────────────────────

def set_status(msg):
    if status_var:
        status_var.set(msg)


def insert_link(widget, url, display=None):
    """Insert a clickable URL into a Text widget. Each link gets a unique tag."""
    if not url or url == "?":
        widget.insert(tk.END, "(no URL)")
        return
    display = display or url
    # Unique tag per link (counter avoids collisions when same URL inserted twice)
    if not hasattr(widget, "_link_counter"):
        widget._link_counter = 0
    widget._link_counter += 1
    tag_name = f"link_{widget._link_counter}"

    widget.tag_configure(tag_name, foreground=LINK_FG, underline=True)
    widget.tag_bind(tag_name, "<Enter>",
                    lambda _e: widget.config(cursor="hand2"))
    widget.tag_bind(tag_name, "<Leave>",
                    lambda _e: widget.config(cursor=""))
    widget.tag_bind(tag_name, "<Button-1>",
                    lambda _e, u=url: webbrowser.open(u))
    # Insert text with the tag applied in one call — guaranteed correct range
    widget.insert(tk.END, display, tag_name)


def clear_text(widget):
    widget.config(state="normal")
    widget.delete("1.0", tk.END)


def end_text(widget):
    widget.config(state="disabled")


# ─── DETAIL RENDERERS ─────────────────────────────────────────────────────────

def render_filing_base(filing):
    clear_text(detail_text)
    detail_text.insert(tk.END, f"{filing['form']} FILING\n", "heading")
    detail_text.insert(tk.END, f"Filed: {filing['date']}\n\n")
    if filing["items"]:
        detail_text.insert(tk.END, "Items reported:\n", "subheading")
        for raw in str(filing["items"]).split(","):
            code = raw.strip()
            name = ITEM_NAMES.get(code, "unknown")
            detail_text.insert(tk.END, f"  • {code}  {name}\n")
        detail_text.insert(tk.END, "\n")
    detail_text.insert(tk.END, "SEC filing URL:\n", "subheading")
    insert_link(detail_text, filing["url"])
    detail_text.insert(tk.END, "\n\n")


def show_filing_detail(filing):
    render_filing_base(filing)
    # Track this as the currently-rendered detail for Page-mode save.
    state["current_detail"] = {"type": "filing", "filing": filing, "extra": None}
    if filing["form"] == "8-K":
        detail_text.insert(tk.END, "Loading filing content...\n", "muted")
        end_text(detail_text)

        def _load_pr():
            headline, body, kind = fetch_filing_content(
                filing["filing_obj"], items_str=filing.get("items", ""))

            def _ui():
                render_filing_base(filing)
                if headline:
                    label = "PRESS RELEASE" if kind == "press_release" else "FILING DISCLOSURE"
                    detail_text.insert(tk.END, label + "\n", "subheading")
                    detail_text.insert(tk.END, f"{headline}\n\n", "press_headline")
                    if body:
                        detail_text.insert(tk.END, body + "\n", "body")
                    if kind == "filing_text":
                        detail_text.insert(tk.END,
                            "\n(extracted from the 8-K body — open the URL above for the full filing)\n",
                            "muted")
                    # Update current_detail extra with the loaded PR content
                    # so Page-mode save can include it.
                    state["current_detail"] = {
                        "type": "filing", "filing": filing,
                        "extra": {"headline": headline, "body": body, "kind": kind}
                    }
                    # Cache on the filing dict itself too, so Everything-mode
                    # save can pull this content even after the user has
                    # clicked away to another filing.
                    filing["_pr_headline"] = headline
                    filing["_pr_body"]     = body
                    filing["_pr_kind"]     = kind
                else:
                    detail_text.insert(tk.END,
                        "(could not extract content from this filing — open the URL above to view it on SEC.gov)\n",
                        "muted")
                end_text(detail_text)
            root.after(0, _ui)
        threading.Thread(target=_load_pr, daemon=True).start()
    else:
        # 10-K / 10-Q have no in-app extraction. Show a useful placeholder
        # pointing the user to the SEC URL above instead of an empty pane.
        if filing["form"] == "10-K":
            form_label = "Annual Report (10-K)"
            blurb = ("Annual reports contain the full year's financial statements, "
                     "MD&A narrative, risk factors, and corporate governance disclosures.")
        else:
            form_label = "Quarterly Report (10-Q)"
            blurb = ("Quarterly reports cover the most recent fiscal quarter's "
                     "financial statements and management discussion.")
        detail_text.insert(tk.END, f"{form_label}\n\n", "subheading")
        detail_text.insert(tk.END, blurb + "\n\n", "body")
        detail_text.insert(tk.END,
            "Click the SEC filing URL above to read the full filing on SEC.gov. "
            "In-app extraction of 10-K/10-Q sections is planned for a future release.\n",
            "muted")
        end_text(detail_text)


def _render_news_base(article):
    clear_text(detail_text)
    detail_text.insert(tk.END, "NEWS ARTICLE\n", "heading")
    detail_text.insert(tk.END, f"Date:   {article['date']}\n")
    detail_text.insert(tk.END, f"Source: {article['domain']}\n")
    if article.get("tone") not in (None, ""):
        try:
            tone_val = float(article["tone"])
            tone_label = ("positive" if tone_val > 1
                          else "negative" if tone_val < -1
                          else "neutral")
            detail_text.insert(tk.END,
                f"Tone:   {tone_val:+.1f}  ({tone_label})\n")
        except Exception:
            pass
    detail_text.insert(tk.END, "\n")
    detail_text.insert(tk.END, "Headline:\n", "subheading")
    detail_text.insert(tk.END, f"{article['title']}\n\n", "press_headline")
    detail_text.insert(tk.END, "URL:\n", "subheading")
    insert_link(detail_text, article["url"])
    detail_text.insert(tk.END, "\n\n")


def show_news_detail(article):
    _render_news_base(article)
    detail_text.insert(tk.END, "Loading article preview...\n", "muted")
    end_text(detail_text)
    # Track for Page-mode save (preview added when async fetch returns).
    state["current_detail"] = {"type": "news", "article": article, "extra": None}

    def _load_preview():
        # Decode the Google News URL on click (cached in the article dict
        # so subsequent clicks of the same article are instant).
        url = article.get("url", "")
        if url and "news.google.com" in url and not article.get("_decoded"):
            real_url = _decode_google_news_url(url)
            if real_url and real_url != url:
                article["url"] = real_url
                # Refresh domain field from the real URL
                m = re.search(r"https?://([^/]+)", real_url)
                if m:
                    article["domain"] = m.group(1).lower().replace("www.", "")
                article["_decoded"] = True
                # Re-render the base view so the user sees the real URL/domain
                root.after(0, lambda: _render_news_base(article))
                root.after(0, lambda: detail_text.config(state="normal"))
                root.after(0, lambda: detail_text.insert(tk.END,
                    "Loading article preview...\n", "muted"))
                root.after(0, lambda: end_text(detail_text))
                url = real_url
            else:
                article["_decoded"] = True   # don't retry on next click

        preview = fetch_article_preview(url)

        def _ui():
            _render_news_base(article)
            if preview:
                detail_text.insert(tk.END, "Article preview:\n", "subheading")
                detail_text.insert(tk.END, preview + "\n", "body")
            else:
                detail_text.insert(tk.END,
                    "(no preview available — click the URL above to read on the source site)\n",
                    "muted")
            # Update current_detail with the loaded preview for Page-mode save.
            state["current_detail"] = {
                "type": "news", "article": article,
                "extra": {"preview": preview}
            }
            # Cache on article dict too — used by Everything-mode save and by
            # Headlines-mode save to skip re-fetching what we already have.
            article["_preview"] = preview or ""
            end_text(detail_text)
        root.after(0, _ui)
    threading.Thread(target=_load_preview, daemon=True).start()


def show_wiki_detail(entry):
    clear_text(detail_text)
    detail_text.insert(tk.END, "WIKIPEDIA ATTENTION\n", "heading")
    detail_text.insert(tk.END, f"{entry['label']}\n\n")
    if entry.get("url"):
        detail_text.insert(tk.END, "Article:\n", "subheading")
        insert_link(detail_text, entry["url"])
        detail_text.insert(tk.END, "\n\n")
    if entry.get("extract"):
        detail_text.insert(tk.END, "Wikipedia summary:\n", "subheading")
        detail_text.insert(tk.END, entry["extract"] + "\n\n", "body")
    detail_text.insert(tk.END,
        "Pageview spikes indicate moments when many people went looking for "
        "this article — usually because something happened. Cross-reference "
        "with the News and Filings tabs to see what.\n", "muted")
    end_text(detail_text)
    # Track for Page-mode save (synchronous — nothing to fetch).
    state["current_detail"] = {"type": "wiki", "entry": entry, "extra": None}


# ─── LIST POPULATORS ──────────────────────────────────────────────────────────

def populate_filings_list():
    filings_list.delete(0, tk.END)
    for f in state["filings"]:
        label = f"[{f['date']}]  {f['form']:<5}  {f['items_short']}"
        if len(label) > 90:
            label = label[:87] + "..."
        filings_list.insert(tk.END, label)


def populate_news_list():
    news_list.delete(0, tk.END)
    for a in state["news"]:
        label = f"[{a['date']}]  {a['domain']:<25}  {a['title']}"
        if len(label) > 110:
            label = label[:107] + "..."
        news_list.insert(tk.END, label)


def populate_wiki_list():
    wiki_list.delete(0, tk.END)
    for w in state["wiki"]:
        wiki_list.insert(tk.END, w["label"])


def render_header(name, note):
    clear_text(header_text)
    header_text.insert(tk.END, name + "\n", "heading")
    if note:
        header_text.insert(tk.END, note + "\n", "muted")
    header_text.insert(tk.END,
        f"Pulled: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n", "muted")
    end_text(header_text)


def retry_with_term(term):
    """Auto-fill the company input and trigger a fresh dossier build."""
    company_var.set(term)
    fetch_dossier()


def render_no_match(query):
    """
    'Company not found' message in the detail pane. Updated in v1.2 with
    concrete brand→parent and acquired-company examples so the user has
    something actionable to try.
    """
    clear_text(detail_text)
    detail_text.insert(tk.END, "NO SEC MATCH\n", "heading")
    detail_text.insert(tk.END,
        f"Could not resolve '{query}' to a US public company.\n\n", "muted")

    detail_text.insert(tk.END, "Common reasons:\n", "subheading")
    detail_text.insert(tk.END,
        "  • Spelling — typos are the most common cause\n"
        "  • Famous brand, not the company that owns it\n"
        "  • Foreign company — files with home regulator, not SEC EDGAR\n"
        "  • Private company — not required to file SEC reports\n"
        "  • Acquired or delisted — legal entity no longer files\n\n",
        "body")

    detail_text.insert(tk.END, "Try the parent for famous brands:\n", "subheading")
    detail_text.insert(tk.END,
        "  • Budweiser  →  Anheuser-Busch InBev  (ticker BUD)\n"
        "  • iPhone  →  Apple  (AAPL)\n"
        "  • Doritos / Lay's / Mountain Dew  →  PepsiCo  (PEP)\n"
        "  • Instagram / WhatsApp  →  Meta Platforms  (META)\n"
        "  • YouTube / Android / Google  →  Alphabet  (GOOGL)\n"
        "  • Xbox / Windows  →  Microsoft  (MSFT)\n\n",
        "body")

    detail_text.insert(tk.END, "Foreign companies file elsewhere:\n", "subheading")
    detail_text.insert(tk.END,
        "  • Sony, Toyota, Nintendo  →  Japan (TSE, EDINET)\n"
        "  • BP, Shell, Unilever  →  UK (LSE, FCA)\n"
        "  • Samsung, Hyundai  →  South Korea (KRX)\n"
        "  • Nestlé, Roche, Novartis  →  Switzerland (SIX)\n\n",
        "muted")

    detail_text.insert(tk.END,
        "Try a ticker symbol if you know one (WMT, TSLA, MSFT, JPM).\n",
        "muted")
    detail_text.insert(tk.END,
        "\n(News and Attention tabs may still load below for the original term.)\n",
        "muted")
    end_text(detail_text)


def render_suggestions_v2(query, suggestions):
    """
    Did-you-mean panel for low-confidence matches. Each suggestion is a
    clickable link that fills the company field and re-runs the dossier
    build. Used when resolve_company finds candidates but none above the
    confidence threshold.
    """
    clear_text(detail_text)
    detail_text.insert(tk.END, "DID YOU MEAN?\n", "heading")
    detail_text.insert(tk.END,
        f"Your search '{query}' didn't match any company with high "
        f"confidence. Closest matches in SEC EDGAR:\n\n", "muted")

    detail_text.insert(tk.END,
        "Click a suggestion to retry, or refine your search above:\n\n",
        "subheading")

    if not hasattr(detail_text, "_link_counter"):
        detail_text._link_counter = 0

    for s in suggestions:
        detail_text._link_counter += 1
        tag = f"sug_{detail_text._link_counter}"

        detail_text.tag_configure(tag,
            foreground=LINK_FG, underline=True,
            font=("Segoe UI", 11, "bold"))
        detail_text.tag_bind(tag, "<Enter>",
            lambda _e: detail_text.config(cursor="hand2"))
        detail_text.tag_bind(tag, "<Leave>",
            lambda _e: detail_text.config(cursor=""))
        # Re-run with the ticker (most reliable identifier) rather than name
        detail_text.tag_bind(tag, "<Button-1>",
            lambda _e, t=s["ticker"]: retry_with_term(t))

        detail_text.insert(tk.END,
            f"  → {s['name']}  ({s['ticker']})", tag)
        detail_text.insert(tk.END,
            f"   — {s['score']}% match\n", "muted")

    detail_text.insert(tk.END,
        "\nLow confidence usually means a typo, an ambiguous brand name, "
        "or the company you want isn't in SEC EDGAR. Famous brands are "
        "often subsidiaries of larger parent companies that DO file (e.g. "
        "'Budweiser' isn't in EDGAR, but its parent Anheuser-Busch InBev is).\n",
        "muted")
    end_text(detail_text)


# Kept for possible future use, but no longer called from fetch_dossier.
def render_suggestions(query, suggestions):
    """
    Show 'did you mean?' suggestions in the detail pane.
    Each suggestion is clickable — clicking re-runs the lookup with that term.
    """
    clear_text(detail_text)
    detail_text.insert(tk.END, "DID YOU MEAN?\n", "heading")
    detail_text.insert(tk.END,
        f"No SEC EDGAR company found for '{query}'.\n", "muted")
    detail_text.insert(tk.END,
        "(Could be a typo, a private company, or a non-US company.)\n\n",
        "muted")

    if suggestions:
        detail_text.insert(tk.END,
            "Click a suggestion below to retry:\n\n", "subheading")
        for s in suggestions:
            # Unique tag per suggestion
            if not hasattr(detail_text, "_link_counter"):
                detail_text._link_counter = 0
            detail_text._link_counter += 1
            tag_name = f"sug_{detail_text._link_counter}"
            detail_text.tag_configure(tag_name,
                foreground=LINK_FG, underline=True,
                font=("Segoe UI", 11, "bold"))
            detail_text.tag_bind(tag_name, "<Enter>",
                lambda _e: detail_text.config(cursor="hand2"))
            detail_text.tag_bind(tag_name, "<Leave>",
                lambda _e: detail_text.config(cursor=""))
            detail_text.tag_bind(tag_name, "<Button-1>",
                lambda _e, term=s: retry_with_term(term))
            detail_text.insert(tk.END, f"  → {s}\n", tag_name)
        detail_text.insert(tk.END,
            "\n(News and attention will still load below for the original term.)\n",
            "muted")
    else:
        detail_text.insert(tk.END,
            "No close matches found on Wikipedia. "
            "Check spelling and try again.\n", "muted")
    end_text(detail_text)


# ─── MAIN ACTIONS ─────────────────────────────────────────────────────────────

def fetch_dossier():
    global _active_cancel_event

    query = company_var.get().strip()
    if not query:
        set_status("Enter a company name or ticker first.")
        return

    # ── Cancel any in-flight previous query ─────────────────────────────────
    # Signal all threads from the previous dossier to abort. Each old thread
    # holds the OLD event by closure; once .set() is called, they bail
    # before touching state. Then create a fresh event for THIS query.
    _active_cancel_event.set()
    _active_cancel_event = threading.Event()
    my_event = _active_cancel_event   # local closure capture for this query's threads

    # Start timing diagnostic clock
    global _T_START
    _T_START = time.perf_counter()
    _t(f"clicked Build Dossier  ·  query={query!r}")

    btn_fetch.config(state="disabled", text="Fetching...")
    set_status(f"Resolving '{query}'...")

    state.update({"company_name": None, "company_obj": None,
                  "filings": [], "news": [], "wiki": []})
    filings_list.delete(0, tk.END)
    news_list.delete(0, tk.END)
    wiki_list.delete(0, tk.END)
    clear_text(detail_text)
    detail_text.insert(tk.END,
        "Click an item on the left to see details here.\n", "muted")
    end_text(detail_text)

    # Jump the user to the Attention tab (now position 0) — fastest content arrives there.
    if notebook is not None:
        notebook.select(0)

    def _run():
        if my_event.is_set():
            return   # cancelled before resolve started
        try:
            c, name, wiki_name, note, suggestions = resolve_company(query)
            _t("resolve_company returned")
        except Exception as e:
            if not my_event.is_set():
                root.after(0, lambda: set_status(f"Resolve failed: {e}"))
                root.after(0, lambda: btn_fetch.config(state="normal", text="🔍  Build Dossier"))
            return

        if my_event.is_set():
            return   # cancelled during resolve

        if c is None:
            display_name = query
            search_name  = wiki_name or query

            # Low-confidence path: we have candidates but no clear winner.
            # Show them as clickable suggestions, do NOT load filings.
            if suggestions:
                root.after(0, lambda: render_header(query,
                    "(low-confidence match — showing alternatives below.)"))
                root.after(0, lambda s=suggestions: render_suggestions_v2(query, s))
            else:
                # Truly no match — render the no-match help screen.
                root.after(0, lambda: render_header(query,
                    "(not in SEC EDGAR — private company, non-US, or possibly a typo. Showing news + attention only.)"))
                root.after(0, lambda: render_no_match(query))
        else:
            display_name = name or c.display_name
            search_name  = wiki_name or display_name
            state["company_obj"] = c
            state["company_name"] = display_name
            root.after(0, lambda: render_header(display_name, note))

        state["company_name"] = display_name

        # ── Parallel fetch: filings + news + wiki run concurrently ──
        # Total wait = max(filings, news, wiki) instead of sum.
        # Each thread updates its own UI section as it completes.
        pending = {"count": (1 if c is not None else 0) + 2}   # filings + news + wiki
        if pending["count"] == 0:
            pending["count"] = 1   # at least news

        def _section_done():
            if my_event.is_set():
                return   # cancelled — don't update UI for an abandoned query
            pending["count"] -= 1
            if pending["count"] <= 0:
                _t("ALL SECTIONS DONE — dossier ready")
                root.after(0, lambda: set_status(
                    f"Dossier ready: {display_name}  ·  "
                    f"{len(state['filings'])} filings  ·  "
                    f"{len(state['news'])} articles  ·  "
                    f"{len(state['wiki'])} pageview rows"))
                root.after(0, lambda: btn_fetch.config(state="normal", text="🔍  Build Dossier"))
            else:
                root.after(0, lambda: set_status(
                    f"{pending['count']} source(s) still loading..."))

        def _fetch_filings_section():
            if c is None or my_event.is_set():
                return
            _t("filings  → start")
            try:
                filings = fetch_filings(c, cancel_event=my_event)
                if my_event.is_set():
                    _t("filings  ⊘ cancelled — discarding result")
                    return
                state["filings"] = filings
                _t(f"filings  ← got {len(filings)} items")
                root.after(0, populate_filings_list)
            except Exception as e:
                if not my_event.is_set():
                    root.after(0, lambda e=e: set_status(f"Filings error: {e}"))
            _section_done()

        def _fetch_news_section():
            if my_event.is_set():
                return
            _t("news     → start")
            try:
                news = fetch_news_google(search_name)
                if my_event.is_set():
                    _t("news     ⊘ cancelled — discarding result")
                    return
                state["news"] = news
                _t(f"news     ← got {len(news)} items")
                root.after(0, populate_news_list)
            except Exception as e:
                if not my_event.is_set():
                    root.after(0, lambda e=e: set_status(f"News error: {e}"))
            _section_done()

        def _fetch_wiki_section():
            if my_event.is_set():
                return
            _t("wiki     → start")
            try:
                wiki = fetch_wiki_pageviews(search_name, original_query=query)
                if my_event.is_set():
                    _t("wiki     ⊘ cancelled — discarding result")
                    return
                state["wiki"] = wiki
                _t(f"wiki     ← got {len(wiki)} items")
                root.after(0, populate_wiki_list)
            except Exception as e:
                if not my_event.is_set():
                    root.after(0, lambda e=e: set_status(f"Wikipedia error: {e}"))
            _section_done()

        root.after(0, lambda: set_status(
            f"Loading filings, news, attention in parallel for {display_name}..."))
        if c is not None:
            threading.Thread(target=_fetch_filings_section, daemon=True).start()
        threading.Thread(target=_fetch_news_section, daemon=True).start()
        threading.Thread(target=_fetch_wiki_section, daemon=True).start()

    threading.Thread(target=_run, daemon=True).start()


def _save_header(name):
    """Common header block used by all three save modes."""
    return [
        "=" * 70,
        "FORBIDDEN INSIGHT — DOSSIER",
        f"Company: {name}",
        f"Pulled:  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 70,
        "",
    ]


def _format_headlines_save(name):
    """
    News-only save with clean spacing and article previews where available.
    Article previews are populated by _prefetch_news_for_save() before this
    function runs (in Headlines mode), so by the time we format, the previews
    should be on the article dicts. Articles where preview fetch failed gracefully
    fall back to date/source/headline/URL only.
    """
    divider = "─" * 70
    lines = _save_header(name)
    lines.append(f"NEWS HEADLINES WITH PREVIEWS  ·  {len(state['news'])} articles")
    lines.append("")
    lines.append(divider)
    lines.append("")

    for a in state["news"]:
        lines.append(f"[{a['date']}]  {a.get('domain', '')}")
        lines.append("")
        lines.append(a.get('title', ''))
        lines.append("")
        lines.append(a.get('url', ''))
        preview = (a.get("_preview") or "").strip()
        if preview:
            lines.append("")
            lines.append(preview)
        lines.append("")
        lines.append(divider)
        lines.append("")

    return "\n".join(lines)


def _format_page_save(name):
    """Save only what's currently rendered in the right-pane detail view."""
    detail = state.get("current_detail") or {}
    kind = detail.get("type")
    lines = _save_header(name)

    if kind == "filing":
        filing = detail.get("filing") or {}
        extra  = detail.get("extra")  or {}
        lines.append(f"{filing.get('form', '')} FILING")
        lines.append(f"Filed: {filing.get('date', '')}")
        lines.append("")
        if filing.get("items"):
            lines.append("Items reported:")
            for raw in str(filing["items"]).split(","):
                code = raw.strip()
                nm   = ITEM_NAMES.get(code, "unknown")
                lines.append(f"  • {code}  {nm}")
            lines.append("")
        lines.append("SEC filing URL:")
        lines.append(f"  {filing.get('url', '')}")
        lines.append("")
        if extra.get("headline"):
            label = "PRESS RELEASE" if extra.get("kind") == "press_release" else "FILING DISCLOSURE"
            lines.append(label)
            lines.append(extra["headline"])
            lines.append("")
            if extra.get("body"):
                lines.append(extra["body"])
                lines.append("")
            if extra.get("kind") == "filing_text":
                lines.append("(extracted from the 8-K body — open the URL above for the full filing)")
                lines.append("")

    elif kind == "news":
        article = detail.get("article") or {}
        extra   = detail.get("extra")   or {}
        lines.append("NEWS ARTICLE")
        lines.append(f"Date:   {article.get('date', '')}")
        lines.append(f"Source: {article.get('domain', '')}")
        if article.get("tone") not in (None, ""):
            try:
                tone_val = float(article["tone"])
                tone_label = ("positive" if tone_val > 1
                              else "negative" if tone_val < -1
                              else "neutral")
                lines.append(f"Tone:   {tone_val:+.1f}  ({tone_label})")
            except Exception:
                pass
        lines.append("")
        lines.append("Headline:")
        lines.append(article.get("title", ""))
        lines.append("")
        lines.append("URL:")
        lines.append(f"  {article.get('url', '')}")
        lines.append("")
        if extra.get("preview"):
            lines.append("Article preview:")
            lines.append(extra["preview"])
            lines.append("")
        else:
            lines.append("(no preview captured — preview may still be loading)")
            lines.append("")

    elif kind == "wiki":
        entry = detail.get("entry") or {}
        lines.append("WIKIPEDIA ATTENTION")
        lines.append(entry.get("label", ""))
        lines.append("")
        if entry.get("url"):
            lines.append("Article:")
            lines.append(f"  {entry['url']}")
            lines.append("")
        if entry.get("extract"):
            lines.append("Wikipedia summary:")
            lines.append(entry["extract"])
            lines.append("")

    else:
        lines.append("(nothing rendered)")

    return "\n".join(lines)


def _prefetch_news_for_save(articles, on_progress=None):
    """
    For Headlines save mode: decode every Google News redirect URL and fetch
    every article preview, in parallel. Mutates each article dict in place
    (adds article['_preview'] and updates article['url'] / ['domain'] / ['_decoded']).

    Workers=6 stays polite to news sites while running ~30% faster than the
    earlier 4-worker setup. Per-item exceptions are swallowed — one bad URL
    never blocks the rest. on_progress(done, total) fires after each article
    completes.
    """
    from concurrent.futures import ThreadPoolExecutor
    import re as _re

    total = len(articles)
    done_count = [0]

    def _work(article):
        try:
            url = article.get("url", "")

            # Decode Google News redirect (if not already decoded by a prior click).
            if url and "news.google.com" in url and not article.get("_decoded"):
                real_url = _decode_google_news_url(url)
                if real_url and real_url != url:
                    article["url"] = real_url
                    m = _re.search(r"https?://([^/]+)", real_url)
                    if m:
                        article["domain"] = m.group(1).lower().replace("www.", "")
                    url = real_url
                article["_decoded"] = True

            # Fetch preview if we don't already have one cached.
            if not article.get("_preview"):
                preview = fetch_article_preview(url)
                article["_preview"] = preview or ""
        except Exception:
            article.setdefault("_preview", "")

        done_count[0] += 1
        if on_progress:
            on_progress(done_count[0], total)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(_work, articles))


def save_dossier():
    if not state["company_name"]:
        set_status("Build a dossier first.")
        return

    mode = save_mode_var.get() if save_mode_var is not None else "headlines"

    # Page mode requires that something be selected/rendered.
    if mode == "page" and not state.get("current_detail"):
        set_status("Nothing rendered yet — click a Filing, News, or Attention "
                   "item first, then Save in Page mode.")
        return

    # Headlines mode requires at least one news article.
    if mode == "headlines" and not state["news"]:
        set_status("No news articles to save in Headlines mode.")
        return

    name = state["company_name"]
    safe = "".join(ch for ch in name if ch.isalnum() or ch in " _-").strip()
    safe = safe.replace(" ", "_")
    date = datetime.now().strftime("%Y%m%d")

    suffix_map = {"page": "page", "headlines": "headlines"}
    suffix     = suffix_map.get(mode, "page")
    default    = f"{safe}_{suffix}_{date}.txt"

    path = filedialog.asksaveasfilename(
        title=f"Save {suffix} as...",
        initialfile=default, defaultextension=".txt",
        filetypes=[("Text file", "*.txt")])
    if not path:
        return

    # Headlines mode does network work (decode Google News URLs + fetch previews).
    # Run it in a background thread with progress reporting so the UI stays alive.
    if mode == "headlines":
        _save_headlines_async(path, name)
        return

    # Page mode is synchronous — it just reads existing state.
    content = _format_page_save(name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    set_status(f"Saved ({mode}): {os.path.basename(path)}")


def _save_headlines_async(path, name):
    """
    Background save for Headlines mode. Prefetches every news article's preview
    (~10-15s for 25 articles with 6 workers), then writes the file. Status bar
    shows progress. Captures the news list at call time so a new dossier
    starting mid-save can't swap the underlying data.
    """
    # Snapshot — a new dossier may replace state["news"] before we finish.
    # We want THIS save to write THIS company's articles regardless.
    snapshot = list(state["news"])
    total = len(snapshot)
    set_status(f"Fetching news previews — 0 of {total}...")

    def _run():
        try:
            def _on_progress(done, tot):
                root.after(0, lambda: set_status(
                    f"Fetching news previews — {done} of {tot}..."))

            _prefetch_news_for_save(snapshot, on_progress=_on_progress)

            root.after(0, lambda: set_status("Writing headlines file..."))
            content = _format_headlines_from(name, snapshot)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            root.after(0, lambda: set_status(
                f"Saved (headlines): {os.path.basename(path)}"))
        except Exception as e:
            root.after(0, lambda e=e: set_status(f"Headlines save failed: {e}"))

    threading.Thread(target=_run, daemon=True).start()


def _format_headlines_from(name, articles):
    """
    Like _format_headlines_save but takes an explicit articles list — so
    callers can pass a snapshot captured at save-start, not whatever
    state["news"] happens to hold at format time.
    """
    divider = "─" * 70
    lines = _save_header(name)
    lines.append(f"NEWS HEADLINES WITH PREVIEWS  ·  {len(articles)} articles")
    lines.append("")
    lines.append(divider)
    lines.append("")

    for a in articles:
        lines.append(f"[{a['date']}]  {a.get('domain', '')}")
        lines.append("")
        lines.append(a.get('title', ''))
        lines.append("")
        lines.append(a.get('url', ''))
        preview = (a.get("_preview") or "").strip()
        if preview:
            lines.append("")
            lines.append(preview)
        lines.append("")
        lines.append(divider)
        lines.append("")

    return "\n".join(lines)


def replay_splash():
    # Pause BGM so splash audio plays cleanly; resume after.
    if bgm_channel is not None:
        try: bgm_channel.pause()
        except Exception: pass
    show_splash(root)
    if bgm_channel is not None:
        try: bgm_channel.unpause()
        except Exception: pass


# ─── LOGO LOAD ────────────────────────────────────────────────────────────────

def load_logo(path, height):
    try:
        from PIL import Image, ImageTk
        img = Image.open(path).convert("RGBA")
        ratio = height / img.height
        w = int(img.width * ratio)
        img = img.resize((w, height), Image.LANCZOS)
        return ImageTk.PhotoImage(img)
    except Exception:
        return None


# ─── MAIN UI ──────────────────────────────────────────────────────────────────

def main():
    global root, company_var, status_var, btn_fetch
    global filings_list, news_list, wiki_list, header_text, detail_text, notebook
    global SEC_IDENTITY

    # ── First-run SEC-identity gate (before any window or any fetch) ─────────
    # EDGAR rejects requests without a real name+email User-Agent, so the tool
    # is inert until this exists. Runs on its own Tk root, wizard-style.
    if not identity_is_valid(*load_identity()):
        if not prompt_identity(force=True):
            sys.exit(0)
    SEC_IDENTITY = edgar_identity_string()
    os.environ["EDGAR_IDENTITY"] = SEC_IDENTITY

    root = tk.Tk()
    try:
        root.iconbitmap(os.path.join(APP_DIR, "ForbiddenInsight.ico"))
    except Exception:
        pass
    root.title("ForbiddenInsight v1.3 — Forbidden Cheese Development")
    root.geometry("1280x780")
    root.minsize(900, 560)
    root.configure(bg=DARK_BG)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TNotebook", background=DARK_BG, borderwidth=0)
    style.configure("TNotebook.Tab", background=PANEL_BG, foreground=BTN_FG,
                    padding=[14, 6], font=("Segoe UI", 9, "bold"))
    style.map("TNotebook.Tab",
              background=[("selected", ACCENT)],
              foreground=[("selected", "white")])
    style.configure("TPanedwindow", background=DARK_BG)

    root.update()
    show_splash(root)
    # After splash: start BGM and pre-warm edgartools.
    # Both are isolated from the splash decode loop now, no GIL contention.
    init_bgm()
    threading.Thread(target=prewarm_edgar, daemon=True).start()
    # Clean BGM/pygame shutdown when user closes the window.
    root.protocol("WM_DELETE_WINDOW", lambda: (stop_bgm(), root.destroy()))

    def mkbtn(parent, label, cmd, bg=PANEL_BG, fg=BTN_FG, w=12, bold=False):
        font = ("Segoe UI", 10, "bold") if bold else ("Segoe UI", 10)
        return tk.Button(parent, text=label, command=cmd,
            width=w, font=font, relief="flat",
            bg=bg, fg=fg, activebackground="#2e2e50",
            activeforeground=fg, cursor="hand2", padx=4)

    # Toolbar
    frm_top = tk.Frame(root, bg=DARK_BG, pady=8, padx=10)
    frm_top.pack(fill="x")

    tk.Label(frm_top, text="Company:", font=("Segoe UI", 10, "bold"),
             fg=BTN_FG, bg=DARK_BG).pack(side="left")

    company_var = tk.StringVar()
    entry = tk.Entry(frm_top, textvariable=company_var,
                     font=("Consolas", 12, "bold"),
                     bg=TEXT_BG, fg="white", insertbackground=ACCENT,
                     relief="flat", bd=4, width=24)
    entry.pack(side="left", padx=(6, 10), ipady=3)
    entry.bind("<Return>", lambda _e: fetch_dossier())

    btn_fetch = mkbtn(frm_top, "🔍  Build Dossier", fetch_dossier,
                      bg=ACCENT, fg="white", w=18, bold=True)
    btn_fetch.config(activebackground="#c73652")
    btn_fetch.pack(side="left", padx=(0, 8))

    # Save mode selector + Save button (replaces the single v1 Save TXT button)
    global save_mode_var
    save_mode_var = tk.StringVar(value="headlines")

    frm_save = tk.Frame(frm_top, bg=DARK_BG)
    frm_save.pack(side="left", padx=(2, 2))

    tk.Label(frm_save, text="Save mode:",
             font=("Segoe UI", 9), fg="#aaa", bg=DARK_BG
             ).pack(side="left", padx=(0, 4))

    for _val, _lbl in (("page", "Page"),
                       ("headlines", "Headlines")):
        tk.Radiobutton(frm_save, text=_lbl, value=_val, variable=save_mode_var,
                       font=("Segoe UI", 9),
                       fg=BTN_FG, bg=DARK_BG,
                       selectcolor=PANEL_BG,
                       activebackground=DARK_BG,
                       activeforeground=BTN_FG,
                       highlightthickness=0, bd=0,
                       cursor="hand2"
                       ).pack(side="left", padx=2)

    mkbtn(frm_save, "💾  Save TXT", save_dossier, w=12).pack(side="left", padx=(6, 0))

    # ── SEC identity settings (edit the name/email sent to EDGAR) ────────────
    def open_identity_settings():
        global SEC_IDENTITY
        if prompt_identity(existing=load_identity(), force=False):
            SEC_IDENTITY = edgar_identity_string()
            os.environ["EDGAR_IDENTITY"] = SEC_IDENTITY
            try:
                from edgar import set_identity
                set_identity(SEC_IDENTITY)
            except Exception:
                pass
            set_status("SEC identity updated — new lookups will use it.")

    mkbtn(frm_top, "⚙  Identity", open_identity_settings, w=11).pack(side="left", padx=(8, 0))

    # ── BGM volume control (right side of toolbar, before logo) ──
    # Slider goes 0.0 → 0.40. At 0.0 it's effectively muted; 0.40 caps
    # the loudness so it can't drown out the user's other audio.
    global bgm_volume_var
    bgm_volume_var = tk.DoubleVar(value=0.20)

    def _on_bgm_volume(val):
        if bgm_channel is not None:
            try:
                bgm_channel.set_volume(float(val))
            except Exception:
                pass

    frm_bgm = tk.Frame(frm_top, bg=DARK_BG)
    frm_bgm.pack(side="right", padx=(8, 4))

    tk.Label(frm_bgm, text="🔊",
             font=("Segoe UI", 11), fg="#888", bg=DARK_BG
             ).pack(side="left", padx=(0, 4))

    tk.Scale(frm_bgm, variable=bgm_volume_var,
             from_=0.0, to=0.40, resolution=0.01,
             orient="horizontal", length=90,
             command=_on_bgm_volume,
             bg=DARK_BG, fg=BTN_FG,
             troughcolor=PANEL_BG,
             highlightthickness=0, relief="flat",
             showvalue=False, sliderlength=14,
             cursor="hand2"
             ).pack(side="left")

    logo_img = load_logo(LOGO_PATH, LOGO_HEIGHT)
    if logo_img:
        lbl_logo = tk.Label(frm_top, image=logo_img, bg=DARK_BG, cursor="hand2")
        lbl_logo.image = logo_img
        lbl_logo.bind("<Button-1>", lambda _e: replay_splash())
        lbl_logo.pack(side="right", padx=(6, 2))

    # Hint row
    tk.Label(root,
        text="Type a company name (Walmart, Tesla, Ford) or ticker (WMT, TSLA, F)  ·  Click logo to replay splash",
        font=("Segoe UI", 8), fg="#666", bg=DARK_BG
        ).pack(fill="x", padx=14, pady=(0, 4))

    # Header bar
    header_text = tk.Text(root, height=3, wrap="word",
        font=("Segoe UI", 10),
        bg=DARK_BG, fg=TEXT_FG, relief="flat", bd=0,
        padx=14, pady=4, highlightthickness=0)
    header_text.pack(fill="x")
    header_text.tag_configure("heading", font=("Segoe UI", 13, "bold"),
                              foreground=HEAD_FG)
    header_text.tag_configure("muted", foreground="#888")
    header_text.insert(tk.END,
        "No company loaded — type one above and press Enter.\n", "muted")
    end_text(header_text)

    # Two-pane split
    paned = ttk.PanedWindow(root, orient="horizontal")
    paned.pack(fill="both", expand=True, padx=8, pady=4)

    # LEFT PANE: tabs
    left_frame = tk.Frame(paned, bg=DARK_BG)
    paned.add(left_frame, weight=2)

    nb = ttk.Notebook(left_frame)
    nb.pack(fill="both", expand=True)
    notebook = nb   # expose to fetch_dossier so it can default-select Attention tab

    def make_listbox(parent):
        frame = tk.Frame(parent, bg=DARK_BG)
        sb = tk.Scrollbar(frame, bg=PANEL_BG, troughcolor=DARK_BG, relief="flat")
        sb.pack(side="right", fill="y")
        lb = tk.Listbox(frame,
            bg=TEXT_BG, fg=TEXT_FG,
            selectbackground=ACCENT, selectforeground="white",
            font=("Consolas", 9),
            relief="flat", bd=0, highlightthickness=0,
            activestyle="none",
            yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        sb.config(command=lb.yview)
        return frame, lb

    tab_wiki, wiki_list = make_listbox(nb)
    nb.add(tab_wiki, text="  Attention  ")

    def on_wiki_select(_e):
        sel = wiki_list.curselection()
        if sel and state["wiki"]:
            show_wiki_detail(state["wiki"][sel[0]])
    wiki_list.bind("<<ListboxSelect>>", on_wiki_select)

    tab_filings, filings_list = make_listbox(nb)
    nb.add(tab_filings, text="  Filings  ")

    def on_filings_select(_e):
        sel = filings_list.curselection()
        if sel and state["filings"]:
            show_filing_detail(state["filings"][sel[0]])
    filings_list.bind("<<ListboxSelect>>", on_filings_select)

    tab_news, news_list = make_listbox(nb)
    nb.add(tab_news, text="  News  ")

    def on_news_select(_e):
        sel = news_list.curselection()
        if sel and state["news"]:
            show_news_detail(state["news"][sel[0]])
    news_list.bind("<<ListboxSelect>>", on_news_select)

    # RIGHT PANE: detail
    right_frame = tk.Frame(paned, bg=DARK_BG)
    paned.add(right_frame, weight=3)

    sb2 = tk.Scrollbar(right_frame, bg=PANEL_BG, troughcolor=DARK_BG, relief="flat")
    sb2.pack(side="right", fill="y")

    detail_text = tk.Text(right_frame, wrap="word",
        font=("Segoe UI", 10),
        bg=TEXT_BG, fg=TEXT_FG,
        insertbackground="white", selectbackground=ACCENT,
        relief="flat", bd=0, padx=14, pady=10,
        yscrollcommand=sb2.set, highlightthickness=0)
    detail_text.pack(side="left", fill="both", expand=True)
    sb2.config(command=detail_text.yview)

    detail_text.tag_configure("heading", font=("Segoe UI", 13, "bold"),
                              foreground=HEAD_FG, spacing3=6)
    detail_text.tag_configure("subheading", font=("Segoe UI", 10, "bold"),
                              foreground=ACCENT, spacing3=2)
    detail_text.tag_configure("press_headline", font=("Segoe UI", 11, "bold"),
                              foreground="white", spacing3=4)
    detail_text.tag_configure("body", font=("Segoe UI", 10), foreground=TEXT_FG)
    detail_text.tag_configure("muted", foreground="#777",
                              font=("Segoe UI", 9, "italic"))
    detail_text.insert(tk.END,
        "Click an item on the left to see details here.\n", "muted")
    end_text(detail_text)

    # Status bar
    status_var = tk.StringVar(value="Ready — type a company name and press Enter.")
    tk.Label(root, textvariable=status_var, anchor="w",
             font=("Consolas", 9), fg=STS_FG, bg=STS_BG,
             padx=10, pady=4
             ).pack(fill="x", side="bottom")

    entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    main()
