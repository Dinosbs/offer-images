#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offer-Bildtausch für admin.vorteile.net
=======================================

Ersetzt in mehreren Offers die Bilder im Reiter „Featured Images“:

    01 T3.jpg             ->  Feature T3 (Small)
    02 T2.jpg             ->  Feature T2 (Medium)
    03 T1.jpg             ->  Feature T1 (Large)
    04 T1 Logo.jpg        ->  Feature T1 with Logo (Large)
    05 Offer Details.jpg  ->  Offer Details Page
    06 T4.jpg             ->  Feature T4 (Medium)
    06 T4 EN.jpg          ->  Feature T4 EN (Medium) – optional. Ohne eigenes EN-Bild wird das
                              T4-Bild übernommen, aber nur bei Offers, die dort schon ein Bild haben.
                              Ein eigenes EN-Bild (Ordner oder „Datei …“) wird immer gesetzt.

Die Bilder werden automatisch im gewählten Ordner gesucht. Alternativ (oder zusätzlich) kann
man je Bildformat über „Datei …“ ein beliebiges Bild auswählen – das hat dann Vorrang.
Ersetzt werden nur die angehakten Bildformate (z. B. nur Feature T1).

Ablauf je Offer:
    https://admin.vorteile.net/offer/edit/<ID> öffnen  ->  sobald der Reiter
    „Featured Images“ sichtbar ist, dorthin wechseln  ->  Bilder in die Felder laden
    ->  „Update“  ->  Seite neu laden und prüfen, ob die Bild-URLs wirklich gewechselt haben.

Einmalige Einrichtung (Eingabeaufforderung / Terminal):
    pip install playwright
    Google Chrome muss installiert sein (sonst wird Microsoft Edge verwendet).

Start:
    python offer_bildtausch.py            eigenes Fenster (wie bisher)
    python offer_bildtausch.py --server   Hintergrund-Dienst für den Banner-Set-Generator

Steuerung aus dem Banner-Set-Generator (--server):
    Das Skript läuft ohne Fenster im Hintergrund und nimmt Aufträge über eine lokale
    Schnittstelle an (nur auf diesem Rechner erreichbar: http://127.0.0.1:47815).
    Im Banner-Set-Generator zeigt „Fertigstellen → Ins Backend laden“ dieselben Einstellungen
    wie hier (Bildfelder, Offer-IDs, Testlauf, Login prüfen, Stopp, Protokoll). Die Bilder
    kommen direkt aus dem Set in Zielauflösung – kein Export, kein Ordner nötig.
    Am einfachsten startet „Banner-Tool starten.bat“ Dienst und Tool zusammen.
    Dort gibt es zwei Wege, gleiches Ergebnis:
      Über Chrome   wie im eigenen Fenster (Ablauf siehe oben).
      Über die API  ohne Chrome und ohne Playwright: Offer lesen -> Bilder hochladen und Größe
                    prüfen -> speichern -> neu lesen und vergleichen. Hat sich außer den Bildern
                    etwas geändert, hält der ganze Lauf an. Der Stand vor dem Speichern liegt in
                    ~/.offer_bildtausch/sicherung. Alte Bilddateien werden nicht gelöscht.
    Unter Windows meldet sich der Dienst außerdem als Link „bsg-bildtausch:“ an, damit
    der Browser ihn später per Klick auf „Dienst starten“ selbst starten kann
    (abmelden: python offer_bildtausch.py --unregister).

Hinweis zum Browser / Login:
    Das Skript startet ein ganz normales Chrome-Fenster (ohne „Testsoftware“-Hinweis,
    mit Erweiterungen und Passwort-Manager) und steuert es über die Chrome-Entwickler-
    schnittstelle. Chrome erlaubt das seit Version 136 nur mit einem eigenen Profil, nicht
    mit dem normalen Hauptprofil – daher beim ersten Mal in diesem Fenster einmal im
    Backend einloggen, die Anmeldung bleibt gespeichert. Ist man nicht eingeloggt, meldet
    das Skript den Fehler, wartet und legt nach dem Login automatisch los.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import http.server
import json
import os
import queue
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter import font as tkfont
    from tkinter.scrolledtext import ScrolledText
except ImportError:          # Python ohne Tk: nur der Dienst-Modus (--server) ist nutzbar
    tk = None

# =============================================================================
# Einstellungen – hier anpassen, falls sich das Backend ändert
# =============================================================================
BASE_URL = "https://admin.vorteile.net"
API_URL = "https://api.vorteile.net"                                 # nur für den direkten Weg (API)
FILES_URL = "https://s3-eu-west-1.amazonaws.com/vorteile/"           # öffentliche Bildadressen
EDIT_PATH = "/offer/edit/{id}"
TAB_NAME = "Featured Images"   # Reiter mit den Bildfeldern
SAVE_BUTTON = "Update"         # Speichern-Button unten rechts


@dataclass(frozen=True)
class ImageField:
    key: str                      # interner Schlüssel
    label: str                    # Feldbeschriftung im Backend (der Anfang des Textes reicht)
    file: str                     # erwarteter Dateiname ohne Endung
    follows: str = ""             # ohne eigenes Bild: dasselbe Bild wie dieses Feld verwenden
    only_if_present: bool = False  # beim Übernehmen (follows) nur ersetzen, wo schon ein Bild ist;
                                   # ein eigenes Bild (Datei … / Ordner) wird immer gesetzt
    api: str = ""                 # Feldname in der API, ohne „Name“ am Ende


# Reihenfolge = Reihenfolge in der Oberfläche. Weitere Felder (z. B. andere EN-Varianten)
# lassen sich einfach ergänzen, z. B.:
#   ImageField("t3_en", "Feature T3 EN (Small)", "01 T3 EN", follows="t3", only_if_present=True,
#              api="imageFeatureSmallEnglish")
IMAGE_FIELDS = (
    ImageField("t3", "Feature T3 (Small)", "01 T3", api="imageFeatureSmall"),
    ImageField("t2", "Feature T2 (Medium)", "02 T2", api="imageFeatureMedium"),
    ImageField("t1", "Feature T1 (Large)", "03 T1", api="imageFeatureLarge"),
    ImageField("t1_logo", "Feature T1 with Logo (Large)", "04 T1 Logo", api="imageFeatureT1"),
    ImageField("details", "Offer Details Page", "05 Offer Details", api="imageOfferDetails"),
    ImageField("t4", "Feature T4 (Medium)", "06 T4", api="imageFeatureT4"),
    ImageField("t4_en", "Feature T4 EN (Medium)", "06 T4 EN", follows="t4", only_if_present=True,
               api="imageFeatureT4English"),
)
FIELD_BY_KEY = {f.key: f for f in IMAGE_FIELDS}
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".svg")   # erlaubt laut Backend: JPEG, JPG, PNG, SVG

APP_DIR = Path.home() / ".offer_bildtausch"
PROFILE_DIR = APP_DIR / "browser-profil"
SETTINGS_FILE = APP_DIR / "einstellungen.json"
LOG_FILE = APP_DIR / "protokoll.log"
SCREENSHOT_DIR = APP_DIR / "fehler-screenshots"
BACKUP_DIR = APP_DIR / "sicherung"          # Stand jedes Offers vor dem Speichern (nur API-Weg)
CREDENTIALS_FILE = APP_DIR / "zugang.dat"   # API-Anmeldung, mit Windows-DPAPI verschlüsselt

LOAD_TIMEOUT = 45     # Sekunden, bis die Bearbeitungsseite geladen sein muss
SAVE_TIMEOUT = 180    # Sekunden für Speichern inkl. Upload
PAGE_LOAD_MAX = 0     # Sekunden, die vor „Update“ zusätzlich aufs Fertigladen der ganzen Seite
                      # gewartet wird (0 = nicht warten, nur auf die Bild-Uploads)
UPLOAD_TIMEOUT = 180  # Sekunden, die alle Bild-Uploads zusammen höchstens dauern dürfen
APPEAR_MAX = 10       # Sekunden, die nach den Uploads höchstens aufs Erscheinen der Bilder gewartet wird
RECHECK_MAX = 5       # Sekunden Nachladezeit, bevor ein Bild bei der Kontrolle als „nicht ersetzt“ gilt

ERROR_RE = re.compile(
    r"error|fehler|fail|fehlgeschlagen|invalid|ungültig|exception|denied|verweigert|"
    r"unauthori|forbidden|not found|nicht gefunden|required|erforderlich", re.I)
CONFIRM_PATTERN = (r"^(ja|yes|ok|okay|bestätigen|confirm|speichern|save|update|"
                   r"aktualisieren|weiter|continue|fortfahren)\b")
LOGIN_PATH_RE = re.compile(
    r"/(login|signin|sign-in|anmelden|anmeldung|auth|sso|2fa|two-factor|mfa|otp|verify)(/|$)", re.I)


# =============================================================================
# Hilfsfunktionen
# =============================================================================
def norm_name(s: str) -> str:
    """'01-T3', '01_t3', '01  T3' -> '01 t3'"""
    return re.sub(r"[\s_\-]+", " ", s).strip().lower()


def find_images(folder) -> dict:
    """Sucht die Bilddateien im Ordner. Ergebnis: key -> Liste passender Pfade."""
    found = {f.key: [] for f in IMAGE_FIELDS}
    if not folder:
        return found
    try:
        files = sorted(p for p in Path(folder).iterdir() if p.is_file())
    except OSError:
        return found
    wanted = {norm_name(f.file): f.key for f in IMAGE_FIELDS}
    for p in files:
        if p.suffix.lower() in IMAGE_EXTS and not p.name.startswith("."):
            key = wanted.get(norm_name(p.stem))
            if key:
                found[key].append(p)
    for paths in found.values():
        paths.sort(key=lambda p: IMAGE_EXTS.index(p.suffix.lower()))
    return found


def parse_ids(text: str) -> list:
    """Alle Zahlen aus dem Text, ohne Duplikate (Komma, Leerzeichen, Zeilen, URLs …)."""
    ids = []
    for m in re.finditer(r"\d+", text or ""):
        if m.group() not in ids:
            ids.append(m.group())
    return ids


def md5_of(path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_part(url) -> str:
    """Lesbarer Dateiname aus einer Bild-URL (ohne vorangestellten Hash)."""
    if not url:
        return "kein Bild"
    name = url.split("?", 1)[0].rsplit("/", 1)[-1]
    return re.sub(r"^[0-9a-f]{16,}-", "", name)


def short_url(url: str) -> str:
    u = urlparse(url)
    return (u.path or url)[:80]


def human_size(n: int) -> str:
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


def is_closed_error(e) -> bool:
    s = str(e).lower()
    return ("has been closed" in s or "target closed" in s
            or "browser has disconnected" in s or "connection closed" in s)


def find_chrome(custom=None):
    """Pfad zum installierten Google Chrome (Fallback: Microsoft Edge) oder None."""
    if custom and Path(custom).is_file():
        return str(custom)
    cands = []
    if sys.platform == "win32":
        for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                cands.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
        try:
            import winreg
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe") as k:
                        cands.append(Path(winreg.QueryValue(k, None)))
                except OSError:
                    pass
        except ImportError:
            pass
        for env in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
            base = os.environ.get(env)
            if base:
                cands.append(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    elif sys.platform == "darwin":
        cands += [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                  Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                     "microsoft-edge"):
            p = shutil.which(name)
            if p:
                cands.append(Path(p))
    for c in cands:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            pass
    return None


def open_folder(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


# =============================================================================
# JavaScript, das im Backend ausgeführt wird
# =============================================================================
JS_STATE = r"""
(tabName) => {
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const txt = el => (el.textContent || '').replace(/\s+/g, ' ').trim();
  const login = Array.from(document.querySelectorAll(
      'input[type=password], input[autocomplete="one-time-code"]')).some(vis);
  let header = null;
  for (const h of document.querySelectorAll('h1, h2, h3, h4, .v-toolbar__title')) {
    const m = txt(h).match(/Edit Offer:\s*(.*?)\s*\[#\s*(\d+)\s*\]/i);
    if (m) { header = {name: m[1], id: m[2]}; break; }
  }
  const tabEl = Array.from(document.querySelectorAll('[role=tab]'))
      .find(t => txt(t).toLowerCase() === tabName.toLowerCase());
  const tab = !!tabEl && vis(tabEl);
  const tab_active = !!tabEl && (tabEl.getAttribute('aria-selected') === 'true'
                                 || tabEl.classList.contains('v-tab--active'));
  const snack = Array.from(document.querySelectorAll('.v-snack__wrapper'))
      .filter(vis).map(txt).filter(Boolean).join(' | ');
  return {login, header, tab, tab_active, snack};
}
"""

JS_CLICK_TAB = r"""
(tabName) => {
  const txt = el => (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const t = Array.from(document.querySelectorAll('[role=tab]')).find(t => txt(t) === tabName.toLowerCase());
  if (!t) return false;
  t.click();
  return true;
}
"""

# Findet zu jeder Feldbeschriftung das <input type=file> und das aktuelle Bild.
JS_FIND_FIELDS = r"""
(fields) => {
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const norm = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const labels = Array.from(document.querySelectorAll('label')).filter(vis);
  const out = {};
  for (const f of fields) {
    const want = norm(f.label);
    const hits = labels.filter(l => {
      const t = norm(l.textContent);
      return t === want || t.startsWith(want + ' ');
    });
    if (hits.length !== 1) { out[f.key] = {ok: false, count: hits.length}; continue; }
    const lab = hits[0];
    let input = lab.htmlFor ? document.getElementById(lab.htmlFor) : null;
    if (!input || input.type !== 'file') {
      const box = lab.closest('.v-input');
      input = box ? box.querySelector('input[type=file]') : null;
    }
    if (!input) { out[f.key] = {ok: false, count: 1, noInput: true}; continue; }
    input.setAttribute('data-bildtausch', f.key);
    const row = lab.closest('.row') || (lab.closest('.v-input') || lab).parentElement;
    const link = row ? row.querySelector('a[href]') : null;
    const img = row ? row.querySelector('img[src]') : null;
    // „Fingerabdruck“ der Bildvorschau (außerhalb des Eingabefelds) – ändert sich, sobald ein
    // neues Bild hochgeladen ist und angezeigt wird
    const sig = row ? Array.from(row.querySelectorAll('a[href], img[src], .v-image__image'))
        .filter(e => !e.closest('.v-input'))
        .map(e => e.href || e.src || e.style.backgroundImage || '').join('|') : '';
    out[f.key] = {ok: true, label: (lab.textContent || '').trim(),
                  href: link ? link.href : (img ? img.src : null), sig};
  }
  return out;
}
"""

JS_CONFIRM_DIALOG = r"""
(pattern) => {
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const txt = el => (el.textContent || '').replace(/\s+/g, ' ').trim();
  const dialogs = Array.from(document.querySelectorAll(
      '.v-dialog--active, [role=dialog], [role=alertdialog]')).filter(vis);
  if (!dialogs.length) return null;
  const d = dialogs[dialogs.length - 1];
  const buttons = Array.from(d.querySelectorAll('button')).filter(vis);
  const rx = new RegExp(pattern, 'i');
  const b = buttons.find(b => rx.test(txt(b)));
  if (b) b.setAttribute('data-bildtausch-confirm', '1');
  return {text: txt(d).slice(0, 300), buttons: buttons.map(txt), confirm: b ? txt(b) : null};
}
"""

JS_CLICK_MARKED = r"""
() => {
  const b = document.querySelector('[data-bildtausch-confirm="1"]');
  document.querySelectorAll('[data-bildtausch-confirm]').forEach(e => e.removeAttribute('data-bildtausch-confirm'));
  if (b) b.click();
  return !!b;
}
"""

# Tippt gerade jemand im Login-Formular? (Dann die Seite nicht neu laden.)
JS_LOGIN_IN_USE = r"""
() => {
  const a = document.activeElement;
  if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA') && a.type !== 'hidden') return true;
  return Array.from(document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=checkbox])'))
      .some(i => (i.value || '').length > 0);
}
"""

JS_VALIDATION = r"""
() => Array.from(document.querySelectorAll('.v-input.error--text')).map(i => {
  const l = i.querySelector('label'), m = i.querySelector('.v-messages__message');
  return [l && l.textContent.trim(), m && m.textContent.trim()].filter(Boolean).join(': ');
}).filter(Boolean)
"""


# =============================================================================
# Browser-Steuerung (läuft in eigenem Thread)
# =============================================================================
class StopRequested(Exception):
    pass


class OfferError(Exception):
    pass


@dataclass
class OfferResult:
    offer_id: str
    name: str = ""
    ok: bool = False
    detail: str = ""
    group: str = ""              # z. B. Set-Name, wenn mehrere Sets in einem Lauf


class BatchRunner:
    """Gemeinsamer Ablauf beider Wege (Chrome und API): Aufträge, Fortschritt, Ergebnisse.
    Die Unterklasse liefert _process_offer() und die Attribute out, jobs, stop_event."""

    def log(self, text, level="info"):
        self.out.put(("log", text, level))

    def status(self, text, level="info"):
        self.out.put(("status", text, level))

    def submit(self, kind, **kwargs):
        self.stop_event.clear()
        self.jobs.put((kind, kwargs))

    def shutdown(self):
        self.stop_event.set()
        self.jobs.put(None)

    def _screenshot(self, oid):
        """Nur beim Weg über Chrome möglich."""

    def _job_run(self, ids, files, dry_run=False, only_if_present=None):
        if only_if_present is None:      # ohne Angabe: vorsichtig – Regel für alle markierten Felder
            only_if_present = [k for k in files if FIELD_BY_KEY[k].only_if_present]
        return self._job_batch([{"label": "", "ids": ids, "files": files,
                                 "only_if_present": only_if_present}], dry_run)

    def _job_batch(self, groups, dry_run=False):
        """Mehrere Aufträge nacheinander (z. B. ein Set je Bild, jedes mit eigenen Offer-IDs).
        groups: [{"label", "ids", "files": {key: pfad}, "only_if_present": [keys]}]"""
        total = sum(len(g["ids"]) for g in groups)
        results = []
        mode = "TESTLAUF – nichts wird gespeichert" if dry_run else "Bilder werden ersetzt"
        if len(groups) == 1:
            self.log(f"Start: {total} Offer(s), {len(groups[0]['files'])} Bild(er) – {mode}", "head")
        else:
            self.log(f"Start: {len(groups)} Sets, {total} Offer(s) – {mode}", "head")
        stopped = False
        for g in groups:
            if len(groups) > 1 or g.get("label"):
                self.log(f"══ {g.get('label') or 'Auftrag'}: {len(g['ids'])} Offer(s), "
                         f"{len(g['files'])} Bild(er)", "head")
            for oid in g["ids"]:
                i = len(results)
                if self.stop_event.is_set():
                    self.log("Gestoppt – restliche Offers werden übersprungen.", "warn")
                    stopped = True
                    break
                self.out.put(("progress", i, total))
                self.status(f"Offer {i + 1} von {total}: {oid} …")
                self.log(f"── Offer {oid}  ({i + 1}/{total})", "head")
                try:
                    res = self._process_offer(oid, g["files"], dry_run, g.get("only_if_present") or [])
                except StopRequested:
                    self.log("   Gestoppt.", "warn")
                    stopped = True
                    break
                except OfferError as e:
                    res = OfferResult(oid, ok=False, detail=str(e))
                    self.log(f"   ✗ {e}", "error")
                    self._screenshot(oid)
                    if isinstance(e, HaltBatch):
                        self.log("Lauf angehalten – die restlichen Offers bleiben unberührt.", "error")
                        stopped = True
                except Exception as e:
                    if is_closed_error(e):
                        raise
                    res = OfferResult(oid, ok=False, detail=f"Technischer Fehler: {str(e).strip().splitlines()[0]}")
                    self.log(f"   ✗ {res.detail}", "error")
                    self.log(traceback.format_exc(), "debug")
                    self._screenshot(oid)
                res.group = g.get("label") or ""
                results.append(res)
                self.out.put(("result", asdict(res)))
                if stopped:                     # angehalten (HaltBatch): kein weiteres Offer anfassen
                    break
            if stopped:
                break

        self.out.put(("progress", len(results), total))
        good = [r for r in results if r.ok]
        bad = [r for r in results if not r.ok]
        skipped = total - len(results)
        summary = f"Fertig: {len(good)} von {total} Offer(s) erfolgreich"
        if bad:
            summary += f", {len(bad)} mit Fehler"
        if skipped:
            summary += f", {skipped} nicht bearbeitet"
        self.log("═" * 50, "head")
        self.log(summary, "warn" if (bad or skipped) else "ok")
        for r in bad:
            self.log(f"   ✗ {r.offer_id}: {r.detail}", "error")
        self.status(summary + ".", "warn" if (bad or skipped) else "ok")
        return results


class NetTracker:
    """Beobachtet die Anfragen der Seite – so wissen wir, wann Upload und Speichern
    wirklich fertig sind und ob der Server einen Fehler gemeldet hat.
    „Schreibende“ Anfragen (POST/PUT/PATCH/DELETE = Upload, Speichern) werden getrennt
    verfolgt, damit Hintergrund-Abfragen der Seite das Warten nicht verlängern."""
    TYPES = ("xhr", "fetch", "document")

    def __init__(self, page):
        self.pending = {}            # request -> (startzeit, methode)
        self.last = time.monotonic()
        self.last_write = time.monotonic()
        self.marked = False
        self.started = 0             # schreibende Anfragen seit mark()
        self.failures = []
        page.on("request", self._on_request)
        page.on("requestfinished", self._on_finished)
        page.on("requestfailed", self._on_failed)
        page.on("response", self._on_response)

    @staticmethod
    def _is_write(req) -> bool:
        return req.method not in ("GET", "HEAD", "OPTIONS")

    def _touch(self, req):
        now = time.monotonic()
        self.last = now
        if self._is_write(req):
            self.last_write = now

    def _on_request(self, req):
        if req.resource_type in self.TYPES:
            self.pending[req] = (time.monotonic(), req.method)
            self._touch(req)
            if self.marked and self._is_write(req):
                self.started += 1

    def _on_finished(self, req):
        if self.pending.pop(req, None) is not None:
            self._touch(req)

    def _on_failed(self, req):
        self._on_finished(req)
        if self.marked and req.resource_type in ("xhr", "fetch") and self._is_write(req):
            self.failures.append(f"{req.method} {short_url(req.url)}: {req.failure or 'abgebrochen'}")

    def _on_response(self, resp):
        req = resp.request
        # Antwort da = Server ist fertig. (Liest die Seite den Inhalt einer Antwort nie aus,
        # meldet Chromium sonst nie „requestfinished“.)
        if self.pending.pop(req, None) is not None:
            self._touch(req)
        if (self.marked and resp.status >= 400 and req.resource_type in ("xhr", "fetch")
                and self._is_write(req)):
            self.failures.append(f"{req.method} {short_url(req.url)}: HTTP {resp.status}")

    def reset(self):
        """Beim Seitenwechsel: Anfragen der alten Seite sind egal."""
        self.pending.clear()
        self.last = self.last_write = time.monotonic()

    def describe_pending(self) -> str:
        now = time.monotonic()
        return ", ".join(f"{m} {short_url(r.url)} ({now - t:.0f}s)" for r, (t, m) in self.pending.items())

    def mark(self):
        self.marked, self.started, self.failures = True, 0, []

    def unmark(self):
        self.marked = False

    def quiet_for(self, writes_only: bool = False) -> float:
        """Sekunden ohne laufende Anfrage. writes_only: nur Upload/Speichern zählt.
        Laufende Uploads zählen immer; lange GET-Abfragen (> 30 s) werden ignoriert."""
        now = time.monotonic()
        for start, method in self.pending.values():
            if method not in ("GET", "HEAD", "OPTIONS"):
                return 0.0
            if not writes_only and now - start < 30:
                return 0.0
        return now - (self.last_write if writes_only else self.last)


class BrowserWorker(BatchRunner, threading.Thread):
    def __init__(self, out: queue.Queue, base_url: str = BASE_URL, headless: bool = False,
                 profile_dir: Path = PROFILE_DIR, chrome_path=None):
        super().__init__(daemon=True, name="browser-worker")
        self.out = out
        self.base_url = base_url.rstrip("/")
        self.base_host = urlparse(self.base_url).hostname
        self.headless = headless
        self.profile_dir = Path(profile_dir)
        self.chrome_path = chrome_path
        self.jobs = queue.Queue()
        self.stop_event = threading.Event()
        self._pw = None
        self.browser = None
        self.ctx = None
        self.page = None
        self.net = None
        self.proc = None
        self._disconnected = True

    # ---------------------------------------------------------------- Hauptschleife
    def run(self):
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                self._pw = pw
                while True:
                    item = self.jobs.get()
                    if item is None:
                        break
                    kind, kwargs = item
                    result = None
                    try:
                        self._ensure_browser()
                        if kind == "login":
                            result = self._job_login(**kwargs)
                        elif kind == "run":
                            result = self._job_run(**kwargs)
                        elif kind == "batch":
                            result = self._job_batch(**kwargs)
                    except StopRequested:
                        self.log("Abgebrochen.", "warn")
                        self.status("Abgebrochen.", "warn")
                    except Exception as e:
                        if is_closed_error(e):
                            self.log("Das Chrome-Fenster wurde geschlossen – Vorgang abgebrochen.", "error")
                            self.status("Chrome geschlossen – beim nächsten Start wird es neu geöffnet.", "error")
                            self._forget_browser()
                        else:
                            self.log(f"Fehler: {e}", "error")
                            self.log(traceback.format_exc(), "debug")
                            self.status("Fehler – siehe Protokoll.", "error")
                    finally:
                        self.out.put(("job_done", kind, result))
                self._close_browser()
        except Exception as e:
            self.log(f"Die Browser-Steuerung konnte nicht gestartet werden: {e}", "error")
            self.log(traceback.format_exc(), "debug")
            self.out.put(("job_done", "fatal", None))

    # ---------------------------------------------------------------- Browser (normales Chrome)
    def _devtools_endpoint(self):
        """WebSocket-Adresse eines laufenden Chrome mit dem Tool-Profil – oder None."""
        try:
            first, path = (self.profile_dir / "DevToolsActivePort").read_text().split()[:2]
            port = int(first)
        except Exception:
            return None
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # localhost nie über Proxy
            with opener.open(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
                info = json.loads(r.read().decode("utf-8"))
            return info.get("webSocketDebuggerUrl") or f"ws://127.0.0.1:{port}{path}"
        except Exception:
            return None

    def _start_chrome(self):
        """Startet das installierte Chrome ganz normal – nur mit eigenem Profil und
        eingeschalteter Entwicklerschnittstelle (kein „Testsoftware“-Modus)."""
        exe = find_chrome(self.chrome_path)
        if not exe:
            raise RuntimeError("Google Chrome wurde nicht gefunden. Bitte Chrome installieren "
                               "oder beim Start den Pfad zu chrome.exe auswählen.")
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        try:
            (self.profile_dir / "DevToolsActivePort").unlink()
        except OSError:
            pass
        args = [exe, "--remote-debugging-port=0", f"--user-data-dir={self.profile_dir}",
                "--no-first-run", "--no-default-browser-check", "--disable-search-engine-choice-screen",
                # weiterarbeiten, auch wenn das Fenster verdeckt/im Hintergrund ist (sonst bremst Chrome)
                "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding"]
        args += ["--headless=new", "--window-size=1600,1000"] if self.headless else ["--start-maximized"]
        if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
            args.append("--no-sandbox")            # Chrome startet als root unter Linux sonst nicht
        args.append("about:blank")
        kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if sys.platform == "win32":
            kw["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0)
                                   | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        else:
            kw["start_new_session"] = True
        self.proc = subprocess.Popen(args, **kw)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 30:
            ws = self._devtools_endpoint()
            if ws:
                return ws, exe
            if self.proc.poll() is not None and time.monotonic() - t0 > 3:
                raise RuntimeError("Ein Chrome-Fenster mit dem Profil des Tools ist schon offen, lässt sich "
                                   "aber nicht steuern. Bitte dieses Chrome-Fenster schließen und erneut starten.")
            time.sleep(0.25)
        raise RuntimeError("Chrome wurde gestartet, ist aber nicht erreichbar "
                           "(evtl. sperrt eine Firmenrichtlinie die Chrome-Entwicklerschnittstelle).")

    def _ensure_browser(self):
        if self.browser is not None and not self._disconnected:
            if self._devtools_endpoint() is None:       # Chrome wurde inzwischen geschlossen
                self._forget_browser()
            else:
                try:
                    if self.page is None or self.page.is_closed():
                        self.page = self.ctx.new_page()
                        self._setup_page()
                    self.page.bring_to_front()
                    return
                except Exception:
                    self._forget_browser()

        self.status("Chrome wird gestartet …")
        ws = self._devtools_endpoint()            # läuft das Tool-Chrome noch von vorhin?
        if ws:
            how = "bereits geöffnetes Chrome-Fenster"
        else:
            ws, exe = self._start_chrome()
            how = Path(exe).name
        self.browser = self._pw.chromium.connect_over_cdp(ws)
        self._disconnected = False
        self.browser.on("disconnected", lambda *_: setattr(self, "_disconnected", True))
        self.ctx = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
        blank = [p for p in self.ctx.pages
                 if p.url in ("about:blank", "chrome://newtab/", "chrome://new-tab-page/")]
        self.page = blank[0] if blank else self.ctx.new_page()
        self._setup_page()
        try:
            self.page.bring_to_front()
        except Exception:
            pass
        self.log(f"Chrome bereit ({how}).")

    def _setup_page(self):
        self.page.set_default_timeout(30_000)
        self.net = NetTracker(self.page)
        self.page.on("dialog", self._on_dialog)

    def _on_dialog(self, dialog):
        if dialog.type != "beforeunload":
            self.log(f"   Browser-Hinweis ({dialog.type}): {dialog.message} → bestätigt", "warn")
        try:
            dialog.accept()
        except Exception:
            pass

    def _forget_browser(self):
        self.browser = None
        self.ctx = None
        self.page = None
        self._disconnected = True

    def _close_browser(self):
        """Beim Beenden des Tools: das Tool-Chrome sauber schließen (Cookies werden gespeichert)."""
        if self.browser is not None and not self._disconnected:
            try:
                self.browser.new_browser_cdp_session().send("Browser.close")
            except Exception:
                pass
            try:
                self.browser.close()
            except Exception:
                pass
        if self.proc is not None:
            try:
                self.proc.wait(timeout=10)
            except Exception:
                try:
                    self.proc.terminate()
                except Exception:
                    pass
        self._forget_browser()

    # ---------------------------------------------------------------- kleine Bausteine
    def _check_stop(self):
        if self.stop_event.is_set():
            raise StopRequested()

    def _eval(self, js, arg=None):
        try:
            return self.page.evaluate(js, arg)
        except Exception as e:
            if is_closed_error(e):
                raise
            return None            # z. B. während einer Navigation

    def _state(self):
        return self._eval(JS_STATE, TAB_NAME)

    def _is_login_url(self) -> bool:
        try:
            u = urlparse(self.page.url)
        except Exception:
            return False
        if u.scheme not in ("http", "https"):
            return False
        if u.hostname and self.base_host and u.hostname != self.base_host:
            return True                         # Weiterleitung zu einem Login-Anbieter
        return bool(LOGIN_PATH_RE.search(u.path or ""))

    def _on_login_page(self, st=None) -> bool:
        st = st if st is not None else self._state()
        return self._is_login_url() or bool(st and st.get("login"))

    def _wait_quiet(self, min_quiet=1.0, timeout=30.0, writes_only=False) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.net.quiet_for(writes_only) >= min_quiet:
                return True
            self.page.wait_for_timeout(150)
        what = "Upload" if writes_only else "Seite"
        self.log(f"{what} nach {timeout:.0f}s nicht ruhig – offen: {self.net.describe_pending()}", "debug")
        return False

    def _goto(self, url):
        from playwright.sync_api import Error as PWError, TimeoutError as PWTimeout
        self.net.reset()
        try:
            self.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except PWTimeout:
            self.log("   Seitenaufruf dauert ungewöhnlich lange …", "warn")
        except PWError as e:
            if is_closed_error(e):
                raise
            msg = str(e)
            if "interrupted by another navigation" in msg or "ERR_ABORTED" in msg:
                return
            raise OfferError(f"Seite konnte nicht aufgerufen werden: {msg.strip().splitlines()[0]}")

    def _screenshot(self, oid):
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            p = SCREENSHOT_DIR / f"offer_{oid}_{datetime.now():%Y%m%d_%H%M%S}.png"
            self.page.screenshot(path=str(p), full_page=True, timeout=10_000)
            self.log(f"   Screenshot gespeichert: {p}")
        except Exception:
            pass

    @staticmethod
    def _fields(keys):
        return [f for f in IMAGE_FIELDS if f.key in keys]

    # ---------------------------------------------------------------- Login
    def _wait_for_login(self, url=None):
        self.log("✗ NICHT EINGELOGGT. Bitte im geöffneten Chrome-Fenster im Backend einloggen – "
                 "das Skript wartet und macht danach automatisch weiter.", "error")
        self.status("Nicht eingeloggt – bitte im Chrome-Fenster einloggen. Das Skript wartet …", "error")
        self.out.put(("attention",))
        try:
            self.page.bring_to_front()
        except Exception:
            pass
        away = 0
        last_check = time.monotonic()
        while away < 3:                       # 3 s lang keine Login-Seite mehr = eingeloggt
            self._check_stop()
            self.page.wait_for_timeout(1000)
            st = self._state()
            if st is None or self._on_login_page(st):
                away = 0
                # Vielleicht wurde in einem anderen Tab eingeloggt: ab und zu neu laden –
                # aber nur, wenn in diesem Login-Formular gerade niemand tippt.
                if url and time.monotonic() - last_check > 10 and self._eval(JS_LOGIN_IN_USE) is False:
                    last_check = time.monotonic()
                    self._goto(url)
            else:
                away += 1
        self.log("Login erkannt ✓ – es geht weiter.", "ok")
        self.status("Eingeloggt ✓ – Bearbeitung läuft …", "ok")

    # ---------------------------------------------------------------- Offer öffnen
    def _wait_for_editor(self, oid, timeout=LOAD_TIMEOUT, allow_stop=True):
        """Wartet, bis der Reiter „Featured Images“ sichtbar ist, klickt ihn sofort an (ohne auf
        das Laden der General-Seite zu warten) und meldet „editor“, sobald die Offer-Daten da sind."""
        end = time.monotonic() + timeout
        st = None
        err_since = None
        last_click = 0.0
        while time.monotonic() < end:
            if allow_stop:
                self._check_stop()
            cur = self._state()
            if cur is not None:
                st = cur
                if self._on_login_page(cur):
                    return "login", cur
                if cur.get("tab") and not cur.get("tab_active") and time.monotonic() - last_click > 1.0:
                    self._eval(JS_CLICK_TAB, TAB_NAME)          # sofort zu „Featured Images“
                    last_click = time.monotonic()
                h = cur.get("header")
                if h and h.get("id") == str(oid) and h.get("name") and cur.get("tab_active"):
                    return "editor", cur
                snack = cur.get("snack") or ""
                if snack and ERROR_RE.search(snack):
                    err_since = err_since or time.monotonic()
                    if time.monotonic() - err_since > 3:
                        return "error", cur
                else:
                    err_since = None
            self.page.wait_for_timeout(150)
        return "timeout", st

    def _open_editor(self, oid, allow_stop=True) -> str:
        """Öffnet die Bearbeitungsseite (wartet ggf. auf den Login). Gibt den Offer-Namen zurück."""
        url = self.base_url + EDIT_PATH.format(id=oid)
        tries = 0
        while True:
            if allow_stop:
                self._check_stop()
            self._goto(url)
            state, st = self._wait_for_editor(oid, allow_stop=allow_stop)
            if state == "editor":
                return st["header"]["name"]
            if state == "login":
                self._wait_for_login(url)
                continue
            if state == "error":
                raise OfferError(f"Backend meldet: {st.get('snack')}")
            tries += 1
            if tries >= 2:
                h = (st or {}).get("header") or {}
                if h.get("id") == str(oid) and not h.get("name"):
                    raise OfferError("Offer-Daten wurden nicht geladen – gibt es diese ID?")
                if h.get("id") and h.get("id") != str(oid):
                    raise OfferError(f"Es wurde ein anderes Offer angezeigt (# {h.get('id')}).")
                raise OfferError("Bearbeitungsseite wurde nicht geladen (Zeitüberschreitung).")
            self.log("   Seite lädt nicht vollständig – neuer Versuch …", "warn")

    def _find_fields(self, keys, timeout=15.0) -> dict:
        arg = [{"key": f.key, "label": f.label} for f in self._fields(keys)]
        end = time.monotonic() + timeout
        res = None
        while True:
            res = self._eval(JS_FIND_FIELDS, arg)
            if res and all((res.get(k) or {}).get("ok") for k in keys):
                return res
            if time.monotonic() > end:
                break
            self.page.wait_for_timeout(300)
        problems = []
        for f in self._fields(keys):
            info = (res or {}).get(f.key) or {}
            if info.get("ok"):
                continue
            if info.get("count", 0) > 1:
                problems.append(f"„{f.label}“ (mehrdeutig)")
            elif info.get("noInput"):
                problems.append(f"„{f.label}“ (kein Datei-Feld)")
            else:
                problems.append(f"„{f.label}“")
        raise OfferError("Bildfeld(er) nicht gefunden: " + ", ".join(problems))

    # ---------------------------------------------------------------- Speichern
    def _find_save_button(self):
        loc = self.page.locator("footer").get_by_role("button", name=SAVE_BUTTON, exact=True)
        if loc.count() == 0:
            loc = self.page.get_by_role("button", name=SAVE_BUTTON, exact=True)
        return loc.first if loc.count() else None

    def _handle_confirm_dialog(self) -> bool:
        info = self._eval(JS_CONFIRM_DIALOG, CONFIRM_PATTERN)
        if not info or not info.get("buttons"):
            return False                            # kein Dialog (oder nur Ladeanzeige)
        if not info.get("confirm"):
            raise OfferError(f"Unerwarteter Dialog nach „{SAVE_BUTTON}“: {info.get('text', '')[:200]} "
                             f"(Buttons: {', '.join(info['buttons'])})")
        self.log(f"   Dialog „{info.get('text', '')[:100]}“ → „{info['confirm']}“", "warn")
        self._eval(JS_CLICK_MARKED)
        return True

    def _save(self):
        btn = self._find_save_button()
        if btn is None:
            raise OfferError(f"Button „{SAVE_BUTTON}“ nicht gefunden.")
        snack_before = (self._state() or {}).get("snack", "")
        self.net.mark()
        btn.evaluate("b => b.click()")     # direkter Klick: klappt auch, wenn das Fenster verdeckt ist
        t0 = time.monotonic()
        snack = ""
        dialog_ok_until = t0 + 8           # Bestätigungsdialoge nur kurz nach dem Klick beachten
        while True:
            self.page.wait_for_timeout(200)
            now = time.monotonic()
            if now < dialog_ok_until and self._handle_confirm_dialog():
                dialog_ok_until = 0        # nur einmal bestätigen (Dialog schließt sich animiert)
            s = (self._state() or {}).get("snack", "")
            if s and s != snack_before:
                snack = s
            started = self.net.started > 0                  # Upload/Speichern wurde gesendet
            quiet = self.net.quiet_for(writes_only=True)    # … und ist abgeschlossen
            if snack and ERROR_RE.search(snack) and quiet >= 0.7:
                break
            if started and quiet >= 0.7 and (snack or quiet >= 3.0):
                break
            if not started and now - t0 > 30:
                hints = self._eval(JS_VALIDATION) or []
                raise OfferError(f"Nach Klick auf „{SAVE_BUTTON}“ wurde nichts gespeichert"
                                 + (" – das Formular meldet: " + "; ".join(hints) if hints
                                    else " (evtl. ist ein Pflichtfeld leer)."))
            if now - t0 > SAVE_TIMEOUT:
                raise OfferError("Speichern dauert zu lange (Zeitüberschreitung) – bitte im Backend prüfen.")
        failures = list(self.net.failures)
        self.net.unmark()
        return snack, failures

    # ---------------------------------------------------------------- Bilder setzen & hochladen
    def _set_file(self, f, path):
        """Datei ins Feld setzen – ohne auf andere Uploads zu warten."""
        for attempt in (1, 2):
            self._find_fields([f.key], timeout=5)                 # Feld frisch markieren
            try:
                self.page.set_input_files(f'[data-bildtausch="{f.key}"]', path, timeout=5000)
                break
            except Exception as e:
                if is_closed_error(e) or attempt == 2:
                    raise
                # Feld gerade gesperrt (z. B. während eines anderen Uploads): Uploads abwarten, nochmal
                self._wait_quiet(0.3, UPLOAD_TIMEOUT, writes_only=True)
        self.log(f"   {f.label}  ←  {Path(path).name}")

    def _wait_uploads(self, oid, keys, sig_before) -> list:
        """Lädt die Seite die Bilder schon beim Auswählen hoch, wird hier EINMAL gewartet, bis
        alle Uploads fertig sind und die neuen Bilder erscheinen. Gibt Upload-Fehler zurück."""
        t0 = time.monotonic()
        while self.net.started == 0 and time.monotonic() - t0 < 1.0:
            self.page.wait_for_timeout(100)
        if self.net.started == 0:
            return []                          # diese Seite lädt erst beim „Update“ hoch
        self.status(f"Offer {oid}: Bilder werden hochgeladen …")
        if not self._wait_quiet(0.4, UPLOAD_TIMEOUT, writes_only=True):
            raise OfferError("Bild-Upload dauert zu lange (Zeitüberschreitung).")
        failures = list(self.net.failures)
        arg = [{"key": f.key, "label": f.label} for f in self._fields(keys)]
        t_up = time.monotonic()
        appeared = 0
        while True:                            # neue Bilder erscheinen lassen
            cur = self._eval(JS_FIND_FIELDS, arg) or {}
            appeared = sum(1 for k in keys
                           if (cur.get(k) or {}).get("ok") and cur[k].get("sig", "") != sig_before[k])
            waited = time.monotonic() - t_up
            if (appeared == len(keys) or (appeared == 0 and waited > 3)
                    or (failures and waited > 3) or waited > APPEAR_MAX):
                break
            self.page.wait_for_timeout(200)
        shown = " und angezeigt" if appeared == len(keys) else ""
        self.log(f"   Bilder hochgeladen{shown} ({time.monotonic() - t0:.1f} s)")
        for fail in failures:
            self.log(f"   ✗ Upload-Fehler: {fail}", "warn")
        return failures

    # ---------------------------------------------------------------- ein Offer
    @staticmethod
    def _is_replaced(old, new, path):
        """'neu' = neue Bild-URL, 'gleich' = URL enthält schon den Hash dieser Datei, sonst None."""
        if new and new != old:
            return "neu"
        if new and md5_of(path) in new:
            return "gleich"
        return None

    def _process_offer(self, oid, files: dict, dry_run: bool, only_if_present=()) -> OfferResult:
        name = self._open_editor(oid)            # steht danach schon auf „Featured Images“
        self.log(f"   Geöffnet: „{name}“")
        keys = list(files)
        fields = self._find_fields(keys)
        before = {k: (fields.get(k) or {}).get("href") for k in keys}

        # „Feature T4 EN“ mit übernommenem T4-Bild nur ersetzen, wo das Offer dort schon ein Bild hat
        skipped = [k for k in keys if k in only_if_present and not before[k]]
        for k in skipped:
            self.log(f"   {FIELD_BY_KEY[k].label}: hat kein Bild – "
                     f"{'würde übersprungen' if dry_run else 'übersprungen'}")
        keys = [k for k in keys if k not in skipped]
        note = f" ({', '.join(FIELD_BY_KEY[k].label for k in skipped)} leer – übersprungen)" if skipped else ""

        if dry_run:
            for f in self._fields(keys):
                self.log(f"   {f.label}: aktuell {file_part(before[f.key])}")
            if self._find_save_button() is None:
                raise OfferError(f"Button „{SAVE_BUTTON}“ nicht gefunden.")
            self.log("   ✓ Alle Felder gefunden – Testlauf, nichts geändert.", "ok")
            return OfferResult(oid, name, True, "Testlauf: alle Felder gefunden" + note)
        if not keys:
            return OfferResult(oid, name, True, "nichts zu ersetzen" + note)

        # 1) Alle Dateien sofort nacheinander in die Felder setzen – lädt die Seite schon beim
        #    Auswählen hoch, laufen die Uploads so parallel. Dann EINMAL warten, bis alle fertig
        #    sind und die neuen Bilder erscheinen.
        sig_before = {k: (fields.get(k) or {}).get("sig", "") for k in keys}
        self.net.mark()                                  # Uploads ab hier mitzählen
        for f in self._fields(keys):
            self._set_file(f, files[f.key])
        upload_failures = self._wait_uploads(oid, keys, sig_before)

        # 2) optional zusätzlich aufs Fertigladen der ganzen Seite warten (Standard: aus)
        if PAGE_LOAD_MAX > 0 and self.net.quiet_for() < 0.3:
            self.status(f"Offer {oid}: Seite lädt noch – warte vor dem Speichern …")
            self._wait_quiet(0.3, PAGE_LOAD_MAX)
        self.status(f"Offer {oid}: speichere …")
        snack, failures = self._save()
        snack_is_error = bool(snack and ERROR_RE.search(snack))
        if snack:
            self.log(f"   Meldung des Backends: {snack}", "warn" if snack_is_error else "info")
        if failures:
            raise OfferError("Server meldet Fehler beim Speichern: " + "; ".join(failures[:3]))

        # 3) Kontrolle: neu laden und Bild-URLs vergleichen (entscheidet auch bei unklaren Meldungen)
        self.status(f"Offer {oid}: prüfe …")
        try:
            self._open_editor(oid, allow_stop=False)    # Kontrolle auch nach „Stopp“ noch abschließen
            after = self._find_fields(keys)
            if not all(self._is_replaced(before[k], (after.get(k) or {}).get("href"), files[k]) for k in keys):
                self._wait_quiet(0.5, RECHECK_MAX)        # evtl. lädt die Seite noch – nochmal schauen
                after = self._find_fields(keys)
        except StopRequested:
            return OfferResult(oid, name, True, "gespeichert (Kontrolle wegen Stopp übersprungen)")
        bad = []
        for f in self._fields(keys):
            new = (after.get(f.key) or {}).get("href")
            how = self._is_replaced(before[f.key], new, files[f.key])
            if how == "neu":
                self.log(f"   ✓ {f.label}: ersetzt ({file_part(new)})", "ok")
            elif how == "gleich":
                self.log(f"   ✓ {f.label}: war bereits dieses Bild", "ok")
            else:
                bad.append(f.label)
                self.log(f"   ✗ {f.label}: NICHT ersetzt (weiterhin {file_part(new)})", "error")
        if bad:
            what = ("Kein Bild wurde ersetzt" if len(bad) == len(keys)
                    else f"{len(bad)} von {len(keys)} Bild(ern) nicht ersetzt: " + ", ".join(bad))
            raise OfferError(what + (f" – Meldung: {snack}" if snack_is_error else "")
                             + (f" – Upload-Fehler: {upload_failures[0]}" if upload_failures else ""))
        return OfferResult(oid, name, True, f"{len(keys)} Bild(er) ersetzt" + note)

    # ---------------------------------------------------------------- Aufträge
    def _job_login(self, first_id=None):
        if first_id:
            name = self._open_editor(first_id)
            self.log(f"Eingeloggt ✓ – Offer {first_id} „{name}“ ist erreichbar.", "ok")
        else:
            self._goto(self.base_url + "/")
            self.page.wait_for_timeout(2500)
            if self._on_login_page():
                self._wait_for_login(self.base_url + "/")
            self.log("Eingeloggt ✓", "ok")
        self.status("Eingeloggt ✓ – bereit.", "ok")
        return True


# =============================================================================
# Direkter Weg über die API (ohne Chrome)
# =============================================================================
# Ermittelt aus dem Quellcode der Admin-Oberfläche (Bearbeiten-Formular der Offers, Dezember 2026):
#   Lesen      GET   /offer/offer/<id>
#   Hochladen  POST  /file/upload      entityName=offerOffer, fieldName=<feld>Name, file
#   Speichern  PATCH /offer/offer/<id> {"original": <gerade gelesen>, "data": <Formularfelder>}
# „data“ enthält genau die Felder, die auch das Formular schickt – nicht den ganzen Datensatz.
OFFER_ENTITY = "offerOffer"
OFFER_SWITCHES = ("isLive", "hidden", "restricted", "directLink", "disableCrossSelling")
OFFER_TEXTS = (
    "title", "title2", "type", "comment", "description", "description2", "shortDescription",
    "shortDescription2", "teaserDescription", "teaserDescription2", "teaserMedium", "teaserMedium2",
    "howTo", "howTo2", "benefits", "benefits2", "conditions", "conditions2", "tags", "tags2",
    "discount", "discountText", "discountText2", "extensionUrls", "insertTrackingFrame",
    "createdByExternalAdmin", "imageAltText", "imageAltText2")
OFFER_NUMBERS = ("sortOrder", "daysFlaggedNew", "expireBadgeVisibleDays")
OFFER_DATES = ("validFrom", "expiresAt")
OFFER_RELATIONS = ("provider", "partner", "gallery", "brand")
OFFER_IMAGES = (
    "imageFeatureSmall", "imageFeatureSmallEnglish", "imageFeatureMedium", "imageFeatureMediumEnglish",
    "imageFeatureLarge", "imageFeatureLargeEnglish", "imageFeatureT1", "imageFeatureT1English",
    "imageFeatureSquare", "imageOfferDetails", "imageFeatureT4", "imageFeatureT4English",
    "imageFeatureSkyscraper", "imageFeatureSkyscraperEnglish")
CONFLICT_RE = re.compile(r"cannot receive your updates|has updated the form", re.I)


class ApiError(Exception):
    """status 0 = keine (vollständige) Antwort vom Server."""
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class LoginRejected(ApiError):
    pass


class HaltBatch(OfferError):
    """Schwerer Fehler: Das Offer gilt als fehlgeschlagen UND der ganze Lauf wird angehalten."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen nicht folgen – sonst ginge der Anmelde-Token evtl. an einen anderen Server."""
    def redirect_request(self, *args, **kwargs):
        return None


class ApiClient:
    def __init__(self, user, password, api_url=API_URL, files_url=FILES_URL):
        self.user, self.password = user, password
        self.api_url = api_url.rstrip("/")
        self.files_url = files_url.rstrip("/") + "/"
        self.token = None
        self._opener = urllib.request.build_opener(_NoRedirect)

    # ---------------------------------------------------------------- Anfragen
    def _clean(self, text) -> str:
        """Fehlertext kürzen; Passwort und Token dürfen nie im Protokoll landen."""
        text = str(text or "")
        for secret in (self.password, self.token):
            if secret:
                text = text.replace(secret, "•••")
        return re.sub(r"\s+", " ", text).strip()[:300]

    def _send(self, method, path, body=None, content_type=None, auth=True, timeout=60):
        headers = {"Interface": "admin.vorteile.net", "employer": "1", "domain": ".vorteile.net",
                   "Accept": "application/json", "Origin": BASE_URL, "Referer": BASE_URL + "/",
                   "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OfferBildtausch"}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None and content_type is None:
            body, content_type = json.dumps(body, ensure_ascii=False).encode("utf-8"), "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(self.api_url + path, data=body, method=method, headers=headers)
        try:
            with self._opener.open(req, timeout=timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                j = json.loads(raw)
                msg = j.get("message") or j.get("detail") or raw
            except (ValueError, AttributeError):
                msg = raw if not raw.lstrip().startswith("<") else ""
            raise ApiError(e.code, self._clean(msg) or f"HTTP {e.code}") from None
        except (OSError, http.client.HTTPException) as e:        # inkl. URLError und Zeitüberschreitung
            reason = getattr(e, "reason", None) or e
            raise ApiError(0, f"Keine Antwort von {urlparse(self.api_url).hostname}: "
                              f"{self._clean(reason) or type(e).__name__}") from None
        if not raw.strip():
            return None
        try:
            return json.loads(raw)
        except ValueError:
            raise ApiError(0, "Unerwartete Antwort der API (kein JSON).") from None

    def login(self):
        self.token = None
        try:
            d = self._send("POST", "/token", {"grant_type": "password", "username": self.user,
                                              "password": self.password}, auth=False, timeout=30)
        except ApiError as e:
            if e.status in (400, 401, 422):
                raise LoginRejected(e.status, "Anmeldung abgelehnt – bitte E-Mail und Passwort prüfen "
                                              f"(Meldung: {e.message}).") from None
            raise
        self.token = isinstance(d, dict) and (d.get("token") or d.get("access_token")) or None
        if not self.token:
            raise ApiError(0, "Die Anmeldung lieferte keinen Token – die API hat sich offenbar geändert.")

    def call(self, method, path, body=None, content_type=None, timeout=60):
        if not self.token:
            self.login()
        try:
            return self._send(method, path, body, content_type, timeout=timeout)
        except ApiError as e:
            if e.status != 401:
                raise
        self.login()                                             # Token abgelaufen: einmal neu anmelden
        return self._send(method, path, body, content_type, timeout=timeout)

    # ---------------------------------------------------------------- Offers und Dateien
    def get_offer(self, oid) -> dict:
        o = self.call("GET", f"/offer/offer/{oid}")
        if not isinstance(o, dict) or str(o.get("id")) != str(oid):
            raise ApiError(0, f"Offer {oid} wurde nicht gefunden.")
        return o

    def patch_offer(self, oid, original, data):
        return self.call("PATCH", f"/offer/offer/{oid}", {"original": original, "data": data}, timeout=120)

    def upload(self, field_name, filename, data: bytes) -> str:
        """Datei hochladen. Ändert am Offer noch nichts. Ergebnis: Pfad der Datei."""
        ext = Path(filename).suffix.lower()
        mime = {".png": "image/png", ".svg": "image/svg+xml"}.get(ext, "image/jpeg")
        boundary = "----bildtausch" + os.urandom(12).hex()
        parts = []
        for k, v in (("entityName", OFFER_ENTITY), ("fieldName", field_name)):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                      f"Content-Type: {mime}\r\n\r\n").encode() + data + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        res = self.call("POST", "/file/upload", b"".join(parts), f"multipart/form-data; boundary={boundary}",
                        timeout=UPLOAD_TIMEOUT)
        path = res.get("file") if isinstance(res, dict) else None
        if not path or not isinstance(path, str):
            raise ApiError(0, "Der Upload lieferte keinen Dateipfad.")
        return path

    def fetch_file(self, path) -> bytes:
        """Öffentliche Bilddatei laden (ohne Anmeldung)."""
        req = urllib.request.Request(self.files_url + quote(path.lstrip("/")),
                                     headers={"User-Agent": "Mozilla/5.0 OfferBildtausch"})
        try:
            with self._opener.open(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise ApiError(e.code, f"HTTP {e.code}") from None
        except (OSError, http.client.HTTPException) as e:
            raise ApiError(0, self._clean(getattr(e, "reason", None) or e)) from None


def image_size(data: bytes):
    """(Breite, Höhe) aus PNG- oder JPEG-Daten, sonst None (z. B. SVG)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            m = data[i + 1]
            if m == 0xFF:
                i += 1
            elif m == 0x01 or 0xD0 <= m <= 0xD8:
                i += 2
            elif 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            else:
                i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


# Der Server rechnet große Bilder beim Upload herunter (beobachtet: 2700 × 1800 → 2160 × 1440).
# Kleiner als das hier (längste Seite) darf dabei nichts werden; so breit zeigt das Backend die
# größten Angebotsbilder an (1440 × 470).
MIN_SERVER_SIDE = 1440


def arrived_intact(want, have) -> bool:
    """Maße nach dem Upload in Ordnung? Unverändert oder vom Server proportional verkleinert."""
    want, have = tuple(want), tuple(have)
    if want == have:
        return True
    (ww, wh), (hw, hh) = want, have
    if hw > ww or hh > wh or abs(hw * wh - hh * ww) > ww + wh:      # größer, verzerrt oder beschnitten
        return False                                               # (1 px Rundung je Seite ist erlaubt)
    return max(have) >= min(MIN_SERVER_SIDE, max(want))


def image_path(offer: dict, f: ImageField):
    """Aktueller Bildpfad eines Feldes oder None (leer oder nur ein Ordner = kein Bild gesetzt)."""
    p = offer.get(f.api + "Name")
    return p if isinstance(p, str) and p.strip() and not p.endswith("/") else None


def _form_date(key, v):
    """Datum so, wie es das Formular schickt: „JJJJ-MM-TT“ bzw. „JJJJ-MM-TT HH:MM“.
    Die Oberfläche lässt eine vorhandene Uhrzeit weg – hier bleibt sie erhalten."""
    if v is None or v == "":
        return None
    m = re.match(r"^(\d{4}-\d\d-\d\d)(?:[T ](\d\d:\d\d)(?::(\d\d))?)?", v) if isinstance(v, str) else None
    if not m:
        raise OfferError(f"Datum „{key}“ hat ein unerwartetes Format ({str(v)[:40]}) – nichts gespeichert.")
    day, hm, sec = m.group(1), m.group(2), m.group(3)
    if sec and sec != "00":
        return f"{day} {hm}:{sec}"
    return f"{day} {hm}" if hm and hm != "00:00" else day


def _relation_id(key, v):
    if v is None or v == "":
        return None
    if isinstance(v, dict) and v.get("id") is not None:
        return v["id"]
    if isinstance(v, (int, str)) and not isinstance(v, bool):
        return v
    raise OfferError(f"Feld „{key}“ hat eine unerwartete Form – nichts gespeichert. "
                     "Die API hat sich offenbar geändert.")


def build_offer_data(o: dict) -> dict:
    """„data“ für das PATCH: dieselben Felder und Umwandlungen wie im Bearbeiten-Formular."""
    if "title" not in o or not any(b + "Name" in o for b in OFFER_IMAGES):
        raise OfferError("Das Offer kommt in unerwarteter Form aus der API – nichts gespeichert.")
    data = {}
    for k in OFFER_SWITCHES:
        data[k] = False if o.get(k) is None else o[k]
    for k in OFFER_TEXTS:
        data[k] = "" if o.get(k) is None else o[k]
    for k in OFFER_NUMBERS:
        v = o.get(k)
        data[k] = int(v) if isinstance(v, str) and re.fullmatch(r"\s*-?\d+\s*", v) else (v or 0)
    for k in OFFER_DATES:
        data[k] = _form_date(k, o.get(k))
    for k in OFFER_RELATIONS:
        data[k] = _relation_id(k, o.get(k))
    ref = _relation_id("referenceOffer", o.get("referenceOffer"))
    data["referenceOffer"] = "" if ref is None else ref
    data["categories"] = [{"id": _relation_id("categories", c)} for c in (o.get("categories") or [])]
    data["categories_selector"] = -3
    for b in OFFER_IMAGES:
        if b + "Name" in o:
            data[b] = data[b + "Name"] = o[b + "Name"]
    return data


def _normal(v):
    """Vergleichsform: leer = leer (null, "", false, 0, []), Listen von Objekten nach ID sortiert."""
    if isinstance(v, dict):
        return {k: n for k, n in ((k, _normal(x)) for k, x in v.items()) if n is not None} or None
    if isinstance(v, list):
        items = [_normal(x) for x in v]
        if items and all(isinstance(x, dict) and "id" in x for x in items):
            items.sort(key=lambda x: str(x["id"]))
        return items or None
    return None if v is None or v == "" or v == 0 else v          # v == 0 gilt auch für False


def unexpected_changes(before: dict, after: dict, paths: dict) -> list:
    """Alles, was sich außer den Bildern (und Zeitstempel/Bearbeiter) geändert hat.
    paths: {API-Feld: (alter Pfad, neuer Pfad)}. Ergebnis: [(Feld, vorher, nachher)]"""
    allowed = {"updatedAt", "author"}
    for base in paths:
        allowed |= {base, base + "Name"}

    def moved(v):              # abgeleitete Felder, die denselben Bildpfad enthalten (z. B. ganze URL)
        if isinstance(v, str):
            for old, new in paths.values():
                if old:
                    v = v.replace(old, new)
        return v

    out = []
    for k in sorted(set(before) | set(after)):
        a, b = _normal(before.get(k)), _normal(after.get(k))
        if k not in allowed and a != b and moved(a) != b:
            out.append((k, before.get(k), after.get(k)))
    return out


def short_value(v) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = re.sub(r"\s+", " ", s)
    return f"„{s[:77]}…“" if len(s) > 78 else f"„{s}“"


class ApiWorker(BatchRunner, threading.Thread):
    """Erledigt dieselben Aufträge wie BrowserWorker, aber direkt über die API."""

    def __init__(self, out: queue.Queue, client: ApiClient):
        super().__init__(daemon=True, name="api-worker")
        self.out = out
        self.client = client
        self.jobs = queue.Queue()
        self.stop_event = threading.Event()

    def run(self):
        while True:
            item = self.jobs.get()
            if item is None:
                break
            kind, kwargs = item
            result = None
            try:
                if kind == "login":
                    result = self._job_login(**kwargs)
                elif kind == "batch":
                    result = self._job_batch(**kwargs)
            except LoginRejected as e:
                self.out.put(("api_login", False))
                self.log(f"✗ {e}", "error")
                self.status("Anmeldung abgelehnt – bitte im Fenster neu anmelden.", "error")
            except (ApiError, OfferError) as e:
                self.log(f"✗ {e}", "error")
                self.status(str(e), "error")
            except Exception as e:
                self.log(f"Fehler: {e}", "error")
                self.log(traceback.format_exc(), "debug")
                self.status("Fehler – siehe Protokoll.", "error")
            finally:
                self.out.put(("job_done", kind, result))

    def _job_login(self, first_id=None):
        self.client.login()
        if first_id:
            o = self._read(first_id)
            self.log(f"Angemeldet ✓ – Offer {first_id} „{o.get('title') or ''}“ ist lesbar.", "ok")
        else:
            self.log("Angemeldet ✓", "ok")
        self.status("Angemeldet ✓ – bereit.", "ok")
        return True

    def _job_batch(self, groups, dry_run=False):
        self.client.login()        # vorab: falsche Zugangsdaten sollen nicht bei jedem Offer scheitern
        return super()._job_batch(groups, dry_run)

    # ---------------------------------------------------------------- Bausteine
    def _read(self, oid, tries=3) -> dict:
        for n in range(1, tries + 1):
            try:
                return self.client.get_offer(oid)
            except LoginRejected as e:
                raise HaltBatch(str(e)) from None
            except ApiError as e:
                if e.status == 403:
                    raise OfferError(f"Keine Berechtigung, Offer {oid} zu lesen (HTTP 403).") from None
                if n == tries or 0 < e.status < 500:
                    raise OfferError(f"Offer {oid} konnte nicht gelesen werden: {e.message}") from None
                time.sleep(1.5 * n)

    def _backup(self, oid, original):
        folder = BACKUP_DIR / f"{datetime.now():%Y-%m-%d}"
        path = folder / f"{oid}_{datetime.now():%H%M%S}.json"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(original, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            raise OfferError(f"Sicherung konnte nicht geschrieben werden, daher nichts gespeichert: {e}") from None
        return path

    def _upload(self, oid, f, path) -> str:
        """Ein Bild hochladen und prüfen, ob es unverzerrt und in brauchbarer Größe angekommen ist."""
        raw = Path(path).read_bytes()
        stem = re.sub(r"[^A-Za-z0-9]+", "-", Path(path).stem).strip("-")[:80] or f.key
        # Offer-ID im Namen: So teilen sich nie zwei Offers dieselbe Datei. Sonst nähme ein späterer
        # Bildwechsel in der Oberfläche (die alte Dateien löscht) dem anderen Offer das Bild weg.
        name = f"{stem}-{oid}{Path(path).suffix.lower()}"
        for n in (1, 2, 3):
            try:
                new = self.client.upload(f.api + "Name", name, raw)
                break
            except LoginRejected as e:
                raise HaltBatch(str(e)) from None
            except ApiError as e:
                if n == 3 or 0 < e.status < 500:
                    raise OfferError(f"{f.label}: Upload fehlgeschlagen – {e.message}") from None
                time.sleep(1.5 * n)
        for n in (1, 2, 3, 4):
            try:
                got = self.client.fetch_file(new)
                break
            except ApiError as e:
                if n == 4:
                    raise OfferError(f"{f.label}: Das hochgeladene Bild ist nicht abrufbar ({e.message}) – "
                                     "Offer nicht geändert.") from None
                time.sleep(0.8 * n)
        want, have = image_size(raw), image_size(got)
        if not got or (want and have and not arrived_intact(want, have)):
            size = f"{have[0]} × {have[1]} statt {want[0]} × {want[1]} px" if got else "leere Datei"
            raise OfferError(f"{f.label}: Das Bild kam falsch an ({size}) – Offer nicht geändert.")
        dims = f", {want[0]} × {want[1]} px" if want else ""
        if want and have and tuple(want) != tuple(have):
            dims += f", vom Server auf {have[0]} × {have[1]} px verkleinert"
        self.log(f"   {f.label}  ←  {Path(path).name} ({human_size(len(raw))}{dims})")
        return new

    # ---------------------------------------------------------------- ein Offer
    def _process_offer(self, oid, files: dict, dry_run: bool, only_if_present=()) -> OfferResult:
        original = self._read(oid)
        name = str(original.get("title") or "")
        self.log(f"   Gelesen: „{name}“")
        fields = [f for f in IMAGE_FIELDS if f.key in files]
        no_api = [f.label for f in fields if not f.api]
        if no_api:
            raise OfferError("Für diese Bildfelder ist kein API-Feld hinterlegt: " + ", ".join(no_api))
        # „Feature T4 EN“ mit übernommenem T4-Bild nur ersetzen, wo das Offer dort schon ein Bild hat
        skipped = [f for f in fields if f.key in only_if_present and not image_path(original, f)]
        for f in skipped:
            self.log(f"   {f.label}: hat kein Bild – {'würde übersprungen' if dry_run else 'übersprungen'}")
        fields = [f for f in fields if f not in skipped]
        note = f" ({', '.join(f.label for f in skipped)} leer – übersprungen)" if skipped else ""
        data = build_offer_data(original)              # schlägt bei unerwarteter Form schon hier fehl

        if dry_run:
            for f in fields:
                self.log(f"   {f.label}: aktuell {file_part(image_path(original, f))}")
            missing = [k for k in data if k not in original and k != "categories_selector"
                       and k not in OFFER_IMAGES]
            if missing:
                self.log("   Hinweis: Die API liefert diese Felder nicht mit, sie werden leer gesendet "
                         f"(wie in der Oberfläche): {', '.join(missing)}", "warn")
            self.log("   ✓ Offer lesbar, Aufbau wie erwartet – Testlauf, nichts geändert.", "ok")
            return OfferResult(oid, name, True, "Testlauf: Offer lesbar, Aufbau passt" + note)
        if not fields:
            return OfferResult(oid, name, True, "nichts zu ersetzen" + note)

        # 1) Hochladen und kontrollieren. Bis hier ist am Offer noch nichts geändert.
        self.status(f"Offer {oid}: Bilder werden hochgeladen …")
        new = {f.key: self._upload(oid, f, files[f.key]) for f in fields}

        # 2) Unmittelbar vor dem Speichern frisch lesen, sichern, speichern
        self.status(f"Offer {oid}: speichere …")
        unclear = None
        for attempt in (1, 2):
            original = self._read(oid)
            todo = [f for f in fields if image_path(original, f) != new[f.key]]
            if not todo:
                self.log("   ✓ Das Offer hat bereits genau diese Bilder.", "ok")
                return OfferResult(oid, name, True, "hatte bereits diese Bilder" + note)
            data = build_offer_data(original)
            for f in todo:
                data[f.api] = data[f.api + "Name"] = new[f.key]
            backup = self._backup(oid, original)
            try:
                self.client.patch_offer(oid, original, data)
                break
            except LoginRejected as e:
                raise HaltBatch(str(e)) from None
            except ApiError as e:
                if e.status == 400 and CONFLICT_RE.search(e.message) and attempt == 1:
                    self.log("   Jemand hat das Offer gerade geändert – wird neu gelesen …", "warn")
                    time.sleep(1.5)
                    continue
                if e.status == 0 or e.status >= 500:
                    unclear = e.message             # evtl. trotzdem gespeichert: die Kontrolle entscheidet
                    break
                if e.status == 403:
                    raise HaltBatch("Keine Berechtigung, Offers zu speichern (HTTP 403).") from None
                raise OfferError(f"Speichern abgelehnt: {e.message}") from None

        # 3) Kontrolle: neu lesen und mit dem Stand davor vergleichen
        self.status(f"Offer {oid}: prüfe …")
        try:
            after = self._read(oid)
        except OfferError as e:
            raise HaltBatch(f"Gespeichert, aber die Kontrolle war nicht möglich: {e}") from None
        paths = {f.api: (image_path(original, f), new[f.key]) for f in todo}
        odd = unexpected_changes(original, after, paths)
        bad = [f for f in todo if image_path(after, f) != new[f.key]]
        if unclear and len(bad) == len(todo) and not odd:
            raise OfferError(f"Speichern fehlgeschlagen: {unclear}")
        for f in todo:
            if f in bad:
                self.log(f"   ✗ {f.label}: NICHT ersetzt (weiterhin {file_part(image_path(after, f))})", "error")
            else:
                self.log(f"   ✓ {f.label}: ersetzt ({file_part(new[f.key])})", "ok")
        if odd:
            for k, a, b in odd[:12]:
                self.log(f"   ! „{k}“ hat sich mitgeändert: {short_value(a)} → {short_value(b)}", "error")
            self.log(f"   Stand vor dem Speichern: {backup}", "warn")
            raise HaltBatch("Unerwartet geändert: " + ", ".join(k for k, _, _ in odd[:6])
                            + (" …" if len(odd) > 6 else "")
                            + " – bitte dieses Offer im Backend prüfen, bevor es weitergeht.")
        if bad:
            raise OfferError(f"{len(bad)} von {len(todo)} Bild(ern) nicht ersetzt: " + ", ".join(f.label for f in bad))
        return OfferResult(oid, name, True, f"{len(todo)} Bild(er) ersetzt, sonst nichts geändert" + note)


class Credentials:
    """Zugangsdaten für die API: verschlüsselt mit Windows-DPAPI (nur dieser Benutzer auf diesem PC
    kann sie lesen). Ohne Windows bleiben sie nur bis zum Beenden des Dienstes im Speicher."""
    ENTROPY = b"offer_bildtausch/api/v1"
    can_save = sys.platform == "win32"

    def __init__(self, path: Path):
        self.path = path

    def _dpapi(self, data: bytes, protect: bool) -> bytes:
        import ctypes
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.c_void_p)]

        def blob(raw):
            buf = ctypes.create_string_buffer(raw, len(raw))
            return Blob(len(raw), ctypes.cast(buf, ctypes.c_void_p)), buf      # buf muss am Leben bleiben

        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
        ptr = ctypes.POINTER(Blob)
        fn.argtypes = [ptr, ctypes.c_void_p, ptr, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ptr]
        fn.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        src, _keep1 = blob(data)
        ent, _keep2 = blob(self.ENTROPY)
        out = Blob()
        if not fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)

    def load(self):
        if not self.can_save or not self.path.is_file():
            return None
        try:
            d = json.loads(self._dpapi(self.path.read_bytes(), False).decode("utf-8"))
            return d["user"], d["password"]
        except Exception:
            return None                     # anderer Benutzer/PC oder beschädigt: einfach neu anmelden

    def save(self, user, password) -> bool:
        if not self.can_save:
            return False
        raw = json.dumps({"user": user, "password": password}).encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(self._dpapi(raw, True))
        return True

    def clear(self):
        try:
            self.path.unlink()
        except OSError:
            pass


# =============================================================================
# Oberfläche
# =============================================================================
class App:
    def __init__(self, root: tk.Tk, base_url: str = BASE_URL, headless: bool = False,
                 profile_dir: Path = PROFILE_DIR, chrome_path=None):
        self.root = root
        self.base_url = base_url.rstrip("/")
        self.headless = headless
        self.profile_dir = Path(profile_dir)
        self.chrome_override = chrome_path      # per Kommandozeile (--chrome)
        self.chrome_setting = None              # einmal ausgewählt und gespeichert
        self.q = queue.Queue()
        self.worker = None
        self.busy = False
        self.last_dry = False
        self.rows = {}
        self.found = {f.key: [] for f in IMAGE_FIELDS}
        self.manual = {}                        # key -> selbst gewählte Datei (nur für diese Sitzung)
        self._last_pick_dir = None

        root.title(f"Offer-Bildtausch · {urlparse(self.base_url).hostname}")
        self._build()
        self._load_settings()
        self.scan()
        self._update_ids_info()
        self._fit_to_screen()
        root.after(100, self._poll)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _fit_to_screen(self):
        """Fenster nie höher als der Bildschirm (z. B. bei 125–150 % Windows-Skalierung)."""
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w = max(self.root.winfo_reqwidth(), min(900, sw - 40))
        h = min(self.root.winfo_reqheight() + 80, sh - 90)       # + etwas Platz fürs Protokoll
        self.root.minsize(min(760, sw - 40), min(600, sh - 90))
        self.root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - 90 - h) // 2)}")

    # ---------------------------------------------------------------- Aufbau
    def _build(self):
        style = ttk.Style(self.root)
        if sys.platform != "win32" and "clam" in style.theme_names():
            style.theme_use("clam")
        default = tkfont.nametofont("TkDefaultFont")
        if sys.platform == "win32":
            default.configure(family="Segoe UI", size=10)
            tkfont.nametofont("TkTextFont").configure(family="Segoe UI", size=10)
        fam = default.actual("family")
        self.bg = style.lookup("TFrame", "background") or "#f0f0f0"
        self.root.configure(background=self.bg)
        style.configure("Head.TLabel", font=(fam, 15, "bold"))
        style.configure("Sub.TLabel", foreground="#5f6b7a")
        style.configure("TLabelframe.Label", font=(fam, 10, "bold"))
        style.configure("Start.TButton", font=(fam, 10, "bold"), padding=(18, 5))
        style.configure("Small.TButton", padding=(6, 0))
        if style.theme_use() == "clam":       # Windows nutzt den nativen (grünen) Balken
            style.configure("Horizontal.TProgressbar", background="#2f855a", lightcolor="#2f855a",
                            darkcolor="#2f855a", troughcolor="#e6e9ee", bordercolor="#c9ced6")
        mono = ("Consolas", 9) if sys.platform == "win32" else ("DejaVu Sans Mono", 9)

        main = ttk.Frame(self.root, padding=(16, 12, 16, 10))
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        head = ttk.Frame(main)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(head, text="Offer-Bildtausch", style="Head.TLabel").pack(side="left")
        ttk.Label(head, text=f"Featured Images ersetzen · {urlparse(self.base_url).hostname}",
                  style="Sub.TLabel").pack(side="left", padx=(12, 0), pady=(6, 0))

        # 1 · Ordner (optional)
        s1 = ttk.LabelFrame(main, text=" 1 · Bilder-Ordner (optional) ", padding=(10, 6, 10, 8))
        s1.grid(row=2, column=0, sticky="ew")
        s1.columnconfigure(0, weight=1)
        self.folder_var = tk.StringVar()
        ent = ttk.Entry(s1, textvariable=self.folder_var)
        ent.grid(row=0, column=0, sticky="ew", ipady=2)
        ent.bind("<Return>", lambda e: self.scan())
        ent.bind("<FocusOut>", lambda e: self.scan())
        ttk.Button(s1, text="Durchsuchen …", command=self.browse).grid(row=0, column=1, padx=(8, 0))
        ttk.Button(s1, text="Neu einlesen", command=self.scan).grid(row=0, column=2, padx=(6, 0))
        ttk.Button(s1, text="×", width=3, command=self.clear_folder).grid(row=0, column=3, padx=(6, 0))
        self.folder_info = ttk.Label(s1, text="", style="Sub.TLabel")
        self.folder_info.grid(row=1, column=0, columnspan=4, sticky="w", pady=(4, 0))

        # 2 · Bilder
        s2 = ttk.LabelFrame(main, text=" 2 · Welche Bilder ersetzen? ", padding=(10, 6, 10, 8))
        s2.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        s2.columnconfigure(1, weight=1)
        ttk.Label(s2, text="Feld im Backend", style="Sub.TLabel").grid(row=0, column=0, sticky="w",
                                                                     padx=(0, 22), pady=(0, 3))
        ttk.Label(s2, text="Bild", style="Sub.TLabel").grid(row=0, column=1, sticky="w", pady=(0, 3))
        quick = ttk.Frame(s2)
        quick.grid(row=0, column=2, columnspan=2, sticky="e", pady=(0, 3))
        ttk.Button(quick, text="Alle", width=6, style="Small.TButton",
                   command=lambda: self._set_all(True)).pack(side="left")
        ttk.Button(quick, text="Keine", width=6, style="Small.TButton",
                   command=lambda: self._set_all(False)).pack(side="left", padx=(4, 0))
        for i, f in enumerate(IMAGE_FIELDS, start=1):
            var = tk.BooleanVar(value=True)
            cb = ttk.Checkbutton(s2, text=f.label, variable=var, command=lambda k=f.key: self._sync_follow(k))
            cb.grid(row=i, column=0, sticky="w", padx=(0, 22), pady=1)
            st = ttk.Label(s2, text="—")
            st.grid(row=i, column=1, sticky="w")
            pick = ttk.Button(s2, text="Datei …", width=8, style="Small.TButton",
                              command=lambda k=f.key: self.pick_file(k))
            pick.grid(row=i, column=2, sticky="e", padx=(8, 0), pady=1)
            clear = ttk.Button(s2, text="×", width=3, style="Small.TButton",
                               command=lambda k=f.key: self.clear_file(k))
            clear.grid(row=i, column=3, sticky="e", padx=(4, 0), pady=1)
            self.rows[f.key] = {"var": var, "cb": cb, "st": st, "pick": pick, "clear": clear}
        names = " · ".join(f.file for f in IMAGE_FIELDS if not f.follows)
        ttk.Label(s2, text=f"Automatisch: {names} – „Datei …“ hat Vorrang.",
                  style="Sub.TLabel", wraplength=740, justify="left").grid(
            row=len(IMAGE_FIELDS) + 1, column=0, columnspan=4, sticky="w", pady=(5, 0))

        # 3 · IDs
        s3 = ttk.LabelFrame(main, text=" 3 · Offer-IDs ", padding=(10, 6, 10, 8))
        s3.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        s3.columnconfigure(0, weight=1)
        self.ids_text = tk.Text(s3, height=2, wrap="word", relief="solid", borderwidth=1,
                                font=tkfont.nametofont("TkTextFont"), padx=6, pady=4)
        self.ids_text.grid(row=0, column=0, sticky="ew")
        self.ids_text.bind("<<Modified>>", self._on_ids_modified)
        self.ids_info = ttk.Label(s3, text="", style="Sub.TLabel")
        self.ids_info.grid(row=1, column=0, sticky="w", pady=(4, 0))

        # 4 · Start
        s4 = ttk.Frame(main)
        s4.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        s4.columnconfigure(3, weight=1)
        self.btn_start = ttk.Button(s4, text="▶  Start", style="Start.TButton", command=self.start)
        self.btn_start.grid(row=0, column=0, sticky="w")
        self.btn_stop = ttk.Button(s4, text="■  Stopp", command=self.stop)
        self.btn_stop.grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.btn_stop.state(["disabled"])
        self.dry_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(s4, text="Nur prüfen (Testlauf, speichert nichts)",
                        variable=self.dry_var).grid(row=0, column=2, sticky="w", padx=(16, 0))
        self.btn_login = ttk.Button(s4, text="Chrome öffnen / Login prüfen", command=self.check_login)
        self.btn_login.grid(row=0, column=4, sticky="e")

        # Fortschritt & Status
        self.pb = ttk.Progressbar(main, mode="determinate")
        self.pb.grid(row=6, column=0, sticky="ew", pady=(10, 4))
        self.status_lbl = tk.Label(main, text="Bereit. „Start“ öffnet ein normales Chrome (eigenes Profil – beim "
                                              "ersten Mal dort einloggen).", anchor="w", padx=8, pady=5,
                                   bg=self.bg, fg="#1f2933", font=(fam, 10, "bold"), justify="left",
                                   wraplength=860)
        self.status_lbl.grid(row=7, column=0, sticky="ew")

        # Protokoll
        self.log_txt = ScrolledText(main, height=7, wrap="word", state="disabled", font=mono,
                                    relief="solid", borderwidth=1, padx=6, pady=4)
        self.log_txt.grid(row=8, column=0, sticky="nsew", pady=(6, 0))
        main.rowconfigure(8, weight=1)                  # Protokoll wächst mit dem Fenster
        self.log_txt.tag_configure("ok", foreground="#1b7f3b")
        self.log_txt.tag_configure("warn", foreground="#a15c00")
        self.log_txt.tag_configure("error", foreground="#c62828")
        self.log_txt.tag_configure("head", font=(mono[0], mono[1], "bold"))

        foot = ttk.Label(main, text=f"Protokoll & Fehler-Screenshots: {APP_DIR}", style="Sub.TLabel",
                         cursor="hand2")
        foot.grid(row=9, column=0, sticky="w", pady=(6, 0))
        foot.bind("<Button-1>", lambda e: open_folder(APP_DIR))

    # ---------------------------------------------------------------- Eingaben
    def _folder(self):
        s = self.folder_var.get().strip().strip('"')
        return Path(s) if s and Path(s).is_dir() else None

    def browse(self):
        start = self._folder() or Path.home()
        d = filedialog.askdirectory(parent=self.root, initialdir=str(start), title="Bilder-Ordner wählen")
        if d:
            self.folder_var.set(str(Path(d)))
            self.scan()

    def clear_folder(self):
        self.folder_var.set("")
        self.scan()

    def scan(self):
        raw = self.folder_var.get().strip()
        folder = self._folder()
        self.found = find_images(folder)
        self._refresh_rows()
        main_fields = [f for f in IMAGE_FIELDS if not f.follows]      # T4 EN braucht keine eigene Datei
        n = sum(1 for f in main_fields if self.found[f.key])
        own = [f.file for f in IMAGE_FIELDS if f.follows and self.found[f.key]]
        if not raw:
            self.folder_info.configure(text="Kein Ordner – Bilder unten je Feld über „Datei …“ auswählen "
                                            "(oder einen Ordner für die automatische Zuordnung wählen).",
                                       foreground="#5f6b7a")
        elif not folder:
            self.folder_info.configure(text="Ordner nicht gefunden.", foreground="#c62828")
        else:
            extra = f" (+ eigenes {', '.join(own)})" if own else ""
            self.folder_info.configure(text=f"{n} von {len(main_fields)} Bildern im Ordner gefunden{extra}.",
                                       foreground="#1b7f3b" if n == len(main_fields) else "#a15c00")
        return self.found

    def _effective(self, key, _depth=0):
        """(Pfad, Quelle) des Bildes für ein Feld: selbst gewählt > eigene Datei im Ordner >
        dasselbe Bild wie das Feld, dem es folgt (z. B. T4 EN wie T4)."""
        p = self.manual.get(key)
        if p is not None:
            return p, "manuell"
        paths = self.found.get(key) or []
        if paths:
            return paths[0], "ordner"
        lead = FIELD_BY_KEY[key].follows
        if lead and _depth < 3:
            p, _ = self._effective(lead, _depth + 1)
            if p is not None:
                return p, "folgt"
        return None, None

    def _sync_follow(self, key):
        """Haken bei z. B. T4 setzen/entfernen → T4 EN macht mit, solange es T4 folgt."""
        for g in IMAGE_FIELDS:
            if g.follows == key and self._effective(g.key)[1] == "folgt":
                r = self.rows[g.key]
                if not r["cb"].instate(["disabled"]):
                    r["var"].set(self.rows[key]["var"].get())

    def _refresh_rows(self):
        folder = self._folder()
        for f in IMAGE_FIELDS:
            r = self.rows[f.key]
            path, src = self._effective(f.key)
            if path is not None:
                try:
                    size = human_size(path.stat().st_size)
                except OSError:
                    size = "?"
                name = path.name if len(path.name) <= 42 else path.name[:39] + "…"
                if src == "manuell":
                    text, color = f"✓ {name} · {size}   (selbst gewählt)", "#1f4e9c"
                elif src == "folgt":
                    lead = re.sub(r"^Feature\s+", "", FIELD_BY_KEY[f.follows].label)
                    rule = "nur wo vorhanden" if f.only_if_present else "gleiches Bild"
                    text, color = f"= wie {lead}: {name}   ({rule})", "#2e7d6b"
                else:
                    extra = len(self.found[f.key]) - 1
                    text = f"✓ {name} · {size}   (aus Ordner)" + (f"  +{extra} ignoriert" if extra else "")
                    color = "#1b7f3b"
                if r["cb"].instate(["disabled"]):
                    r["cb"].state(["!disabled"])
                    r["var"].set(True)
            else:
                if folder:
                    text, color = f"– {f.file}.jpg nicht im Ordner", "#c62828"
                else:
                    text, color = "– kein Bild", "#5f6b7a"
                r["var"].set(False)
                r["cb"].state(["disabled"])
            r["st"].configure(text=text, foreground=color)
            r["clear"].state(["!disabled"] if f.key in self.manual else ["disabled"])

    def pick_file(self, key):
        f = next(x for x in IMAGE_FIELDS if x.key == key)
        start = self._last_pick_dir or self._folder() or Path.home()
        p = filedialog.askopenfilename(
            parent=self.root, title=f"Bild für „{f.label}“ wählen", initialdir=str(start),
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.svg *.JPG *.JPEG *.PNG *.SVG"), ("Alle Dateien", "*")])
        if not p:
            return
        p = Path(p)
        if p.suffix.lower() not in IMAGE_EXTS:
            messagebox.showerror("Dateityp", "Das Backend akzeptiert nur JPG, PNG oder SVG.", parent=self.root)
            return
        self.manual[key] = p
        self._last_pick_dir = p.parent
        self._refresh_rows()
        self.rows[key]["var"].set(True)          # selbst gewählt = soll ersetzt werden
        self._sync_follow(key)

    def clear_file(self, key):
        self.manual.pop(key, None)
        self._refresh_rows()

    def _set_all(self, value: bool):
        for r in self.rows.values():
            if not r["cb"].instate(["disabled"]):
                r["var"].set(value)

    def _on_ids_modified(self, _e=None):
        if self.ids_text.edit_modified():
            self._update_ids_info()
            self.ids_text.edit_modified(False)

    def _ids(self):
        return parse_ids(self.ids_text.get("1.0", "end"))

    def _update_ids_info(self):
        ids = self._ids()
        if not ids:
            self.ids_info.configure(text="Getrennt durch Komma, Leerzeichen oder Zeilenumbruch – "
                                         "z. B. 10559, 10200, 10199, 10157")
        else:
            shown = ", ".join(ids[:15]) + (f" … (+{len(ids) - 15})" if len(ids) > 15 else "")
            self.ids_info.configure(text=f"{len(ids)} ID(s) erkannt: {shown}")

    # ---------------------------------------------------------------- Aktionen
    def _resolve_chrome(self):
        path = find_chrome(self.chrome_override or self.chrome_setting)
        if path:
            return path
        messagebox.showinfo("Chrome nicht gefunden", "Google Chrome wurde nicht automatisch gefunden.\n"
                            "Bitte im nächsten Fenster das Chrome-Programm (chrome.exe) auswählen.",
                            parent=self.root)
        types = ([("Chrome", "chrome.exe msedge.exe"), ("Programme", "*.exe")] if sys.platform == "win32"
                 else [("Alle Dateien", "*")])
        p = filedialog.askopenfilename(parent=self.root, title="chrome.exe auswählen", filetypes=types)
        if p and Path(p).is_file():
            self.chrome_setting = p
            self._save_settings()
            return p
        return None

    def _ensure_worker(self) -> bool:
        chrome = self._resolve_chrome()
        if not chrome:
            messagebox.showerror("Chrome fehlt", "Ohne Google Chrome kann das Tool nicht arbeiten.",
                                 parent=self.root)
            return False
        if self.worker is None or not self.worker.is_alive():
            self.worker = BrowserWorker(self.q, self.base_url, self.headless, self.profile_dir, chrome)
            self.worker.start()
        else:
            self.worker.chrome_path = chrome
        return True

    def _set_busy(self, busy: bool):
        self.busy = busy
        for b in (self.btn_start, self.btn_login):
            b.state(["disabled"] if busy else ["!disabled"])
        self.btn_stop.state(["!disabled"] if busy else ["disabled"])

    def start(self):
        if self.busy:
            return
        for k, p in list(self.manual.items()):          # inzwischen gelöschte Dateien entfernen
            if not p.is_file():
                self.manual.pop(k)
        self.scan()
        sel = [f for f in IMAGE_FIELDS if self.rows[f.key]["var"].get() and self._effective(f.key)[0]]
        skip = [f for f in IMAGE_FIELDS if f not in sel]
        if not sel:
            messagebox.showerror("Keine Bilder", "Es ist kein Bild ausgewählt.\n\nBitte einen Ordner mit den "
                                 "Bildern wählen oder je Feld über „Datei …“ ein Bild aussuchen – und die "
                                 "gewünschten Felder anhaken.", parent=self.root)
            return
        ids = self._ids()
        if not ids:
            messagebox.showerror("Offer-IDs", "Bitte mindestens eine Offer-ID eintragen.", parent=self.root)
            return
        dry = self.dry_var.get()
        files = {f.key: str(self._effective(f.key)[0]) for f in sel}
        # „nur wo schon ein Bild ist“ gilt nur, wenn das Bild übernommen wird (z. B. T4 EN = T4)
        cond = [f.key for f in sel if f.only_if_present and self._effective(f.key)[1] == "folgt"]
        idl = ", ".join(ids[:20]) + (f" … (+{len(ids) - 20})" if len(ids) > 20 else "")
        if dry:
            msg = (f"Testlauf für {len(ids)} Offer(s):\nEs wird nur geprüft, ob alle Felder gefunden werden – "
                   f"nichts wird hochgeladen oder gespeichert.\n\nIDs: {idl}\n\nStarten?")
        else:
            lines = "\n".join(f"   {Path(files[f.key]).name}  →  {f.label}"
                              + ("   (nur wo schon ein Bild ist)" if f.key in cond else "") for f in sel)
            msg = f"In {len(ids)} Offer(s) werden {len(sel)} Bild(er) ersetzt und gespeichert:\n\n{lines}\n"
            if skip:
                msg += "\nBleiben unverändert:\n" + "\n".join(f"   {f.label}" for f in skip) + "\n"
            msg += f"\nIDs: {idl}\n\nFortfahren?"
        if not messagebox.askyesno("Start bestätigen", msg, parent=self.root):
            return
        self._save_settings()
        if not self._ensure_worker():
            return
        self.last_dry = dry
        self.pb.configure(maximum=len(ids), value=0)
        self._set_busy(True)
        self.worker.submit("run", ids=ids, files=files, dry_run=dry, only_if_present=cond)

    def check_login(self):
        if self.busy:
            return
        ids = self._ids()
        if not self._ensure_worker():
            return
        self._set_busy(True)
        self._status("Chrome wird geöffnet …")
        self.worker.submit("login", first_id=ids[0] if ids else None)

    def stop(self):
        if self.worker and self.busy:
            self.worker.stop_event.set()
            self._log("Stopp angefordert – ein laufendes Offer wird noch sauber abgeschlossen.", "warn")
            self.btn_stop.state(["disabled"])

    # ---------------------------------------------------------------- Rückmeldungen
    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self._log(msg[1], msg[2])
                elif kind == "status":
                    self._status(msg[1], msg[2])
                elif kind == "progress":
                    self.pb.configure(maximum=max(1, msg[2]), value=msg[1])
                elif kind == "attention":
                    self.root.bell()
                elif kind == "job_done":
                    self._job_done(msg[1], msg[2])
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _job_done(self, kind, result):
        self._set_busy(False)
        if kind != "run" or not result:
            return
        good = [r for r in result if r.ok]
        bad = [r for r in result if not r.ok]
        if self.last_dry:
            msg = f"Testlauf: {len(good)} von {len(result)} Offer(s) ohne Probleme."
        else:
            msg = f"{len(good)} von {len(result)} Offer(s) erfolgreich aktualisiert."
        if bad:
            msg += "\n\nProbleme:\n" + "\n".join(f"• {r.offer_id}: {r.detail}" for r in bad[:15])
            messagebox.showwarning("Fertig – mit Problemen", msg, parent=self.root)
        else:
            messagebox.showinfo("Fertig", msg, parent=self.root)

    def _status(self, text, level="info"):
        colors = {"info": (self.bg, "#1f2933"), "ok": ("#e6f4ea", "#14532d"),
                  "warn": ("#fff4e0", "#7a4b00"), "error": ("#fde8e8", "#9b1c1c")}
        bg, fg = colors.get(level, colors["info"])
        self.status_lbl.configure(text=text, bg=bg, fg=fg)

    def _log(self, text, level="info"):
        now = datetime.now()
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(f"{now:%Y-%m-%d %H:%M:%S}  {text}\n")
        except OSError:
            pass
        if level == "debug":            # technische Details nur in die Datei
            return
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", f"{now:%H:%M:%S}  {text}\n", (level,))
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    # ---------------------------------------------------------------- Einstellungen
    def _load_settings(self):
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        self.folder_var.set(data.get("folder", ""))
        self.ids_text.insert("1.0", data.get("ids", ""))
        self.ids_text.edit_modified(False)
        for f in IMAGE_FIELDS:
            self.rows[f.key]["var"].set(bool(data.get("fields", {}).get(f.key, True)))
        self.chrome_setting = data.get("chrome") or None

    def _save_settings(self):
        data = {
            "folder": self.folder_var.get().strip(),
            "ids": self.ids_text.get("1.0", "end").strip(),
            "fields": {k: (r["var"].get() if not r["cb"].instate(["disabled"]) else True)
                       for k, r in self.rows.items()},
            "chrome": self.chrome_setting or "",
        }
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _on_close(self):
        if self.busy and not messagebox.askyesno("Beenden?", "Es läuft noch ein Vorgang. Trotzdem beenden?",
                                                 parent=self.root):
            return
        self._save_settings()
        if self.worker and self.worker.is_alive():
            self.worker.shutdown()
            self.worker.join(timeout=5)
        self.root.destroy()


# =============================================================================
# Dienst-Modus: Steuerung aus dem Banner-Set-Generator (Browser)
# =============================================================================
APP_VERSION = "2.2"
SERVER_PORT = 47815                   # muss zum Banner-Set-Generator passen
PROTOCOL = "bsg-bildtausch"           # Link, mit dem der Browser den Dienst starten kann
TRANSFER_DIR = APP_DIR / "uebergabe"  # vom Browser übergebene Bilder (je Lauf ein Ordner)
KEEP_TRANSFERS = 30                   # so viele Übergabe-Ordner bleiben zur Nachverfolgung
KEEP_BACKUPS = 1000                   # so viele Offer-Sicherungen (API-Weg) bleiben erhalten
MAX_UPLOAD = 200 * 1024 * 1024        # größte einzelne Bilddatei
MAX_EVENTS = 5000                     # Protokollzeilen, die der Browser abholen kann


class BridgeError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def safe_name(name: str) -> str:
    name = Path(str(name or "")).name
    name = re.sub(r"[^\w.\- ()+äöüÄÖÜß]", "_", name).strip(" .")
    return name[:120] or "bild"


class Bridge:
    """Nimmt Aufträge aus dem Browser an und reicht sie weiter: an den ApiWorker (direkt über die
    API) oder an den BrowserWorker (über Chrome), je nach Auswahl auf der Seite „Ins Backend laden“.
    Der Browser holt Status, Fortschritt, Protokoll und Ergebnisse regelmäßig ab."""

    def __init__(self, base_url=BASE_URL, headless=False, profile_dir=PROFILE_DIR, chrome_path=None,
                 port=SERVER_PORT, api_url=API_URL, files_url=FILES_URL):
        self.base_url = base_url.rstrip("/")
        self.api_url, self.files_url = api_url, files_url
        self.headless = headless
        self.profile_dir = Path(profile_dir)
        self.chrome_override = chrome_path
        self.port = port
        self.q = queue.Queue()
        self.worker = None               # BrowserWorker
        self.api_worker = None
        self.active = None               # der Worker des laufenden Vorgangs
        self.credentials = Credentials(CREDENTIALS_FILE)
        self.api = None                  # ApiClient, sobald Zugangsdaten da sind
        self.api_saved = False
        self.lock = threading.Lock()
        self.events = []                 # {"i", "t", "kind", "text", "level", ...}
        self.ev_base = 0                 # Index des ersten noch gehaltenen Eintrags
        self.status = {"text": "Bereit.", "level": "info"}
        self.progress = {"value": 0, "max": 0}
        self.busy = False
        self.job = None                  # "run" | "login"
        self.dry = False
        self.results = []
        self.summary = None
        self.batch_dir = None
        self.httpd = None
        self.started = time.time()
        self.settings = self._load_settings()
        known = self.credentials.load()
        if known:
            self.api, self.api_saved = ApiClient(*known, api_url=api_url, files_url=files_url), True
        threading.Thread(target=self._collect, daemon=True, name="bridge-collector").start()
        self._cleanup_transfers()
        self._cleanup_backups()

    # ---------------------------------------------------------------- Einstellungen (geteilt mit dem Fenster-Modus)
    def _load_settings(self):
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_settings(self):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            data = self._load_settings()
            data.update({k: v for k, v in self.settings.items() if k == "chrome"})
            SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _cleanup_transfers(self):
        try:
            dirs = sorted((p for p in TRANSFER_DIR.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)
        except OSError:
            return
        for p in dirs[KEEP_TRANSFERS:]:
            shutil.rmtree(p, ignore_errors=True)

    def _cleanup_backups(self):
        """Nur die eigenen Sicherungen (<Offer-ID>_<Uhrzeit>.json), älteste zuerst."""
        try:
            files = sorted(BACKUP_DIR.glob("????-??-??/*_??????.json"), key=lambda p: (p.parent.name, p.stat().st_mtime))
            for p in files[:-KEEP_BACKUPS]:
                p.unlink()
        except OSError:
            pass

    # ---------------------------------------------------------------- Rückmeldungen des Workers
    def _add(self, kind, text="", level="info", **extra):
        ev = {"i": self.ev_base + len(self.events), "t": datetime.now().strftime("%H:%M:%S"),
              "kind": kind, "text": text, "level": level}
        ev.update(extra)
        self.events.append(ev)
        if len(self.events) > MAX_EVENTS:
            drop = len(self.events) - MAX_EVENTS
            del self.events[:drop]
            self.ev_base += drop

    def _write_log(self, text):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
        except OSError:
            pass

    def log(self, text, level="info"):
        self._write_log(text)
        if level != "debug":
            with self.lock:
                self._add("log", text, level)

    def _collect(self):
        while True:
            msg = self.q.get()
            kind = msg[0]
            if kind == "log":
                self.log(msg[1], msg[2])
                continue
            with self.lock:
                if kind == "status":
                    self.status = {"text": msg[1], "level": msg[2]}
                    self._add("status", msg[1], msg[2])
                elif kind == "progress":
                    self.progress = {"value": msg[1], "max": msg[2]}
                elif kind == "api_login" and not msg[1]:
                    self.api, self.api_saved = None, False      # abgelehnt: im Fenster neu anmelden
                elif kind == "attention":
                    self._add("attention", "Bitte im Chrome-Fenster des Tools einloggen.", "error")
                elif kind == "result":
                    self.results.append(msg[1])
                    self._add("result", "", "ok" if msg[1].get("ok") else "error", result=msg[1])
                elif kind == "job_done":
                    self.busy = False
                    if msg[1] == "run" or msg[1] == "batch":
                        res = msg[2] or []
                        good = sum(1 for r in res if r.ok)
                        self.summary = {"total": self.progress.get("max", len(res)), "done": len(res),
                                        "ok": good, "failed": len(res) - good, "dry": self.dry}
                    if msg[1] == "fatal":
                        self.worker = None
                    self._add("done", msg[1], "info", summary=self.summary if msg[1] in ("run", "batch") else None)
                    self.job = None

    # ---------------------------------------------------------------- Browser-Steuerung
    def chrome(self):
        return find_chrome(self.chrome_override or self.settings.get("chrome"))

    def _ensure_worker(self):
        exe = self.chrome()
        if not exe:
            raise BridgeError("Google Chrome wurde nicht gefunden. Bitte im Browser-Fenster den Pfad zu "
                              "chrome.exe angeben.", 409)
        if self.worker is None or not self.worker.is_alive():
            self.worker = BrowserWorker(self.q, self.base_url, self.headless, self.profile_dir, exe)
            self.worker.start()
        else:
            self.worker.chrome_path = exe
        return self.worker

    def _ensure_api_worker(self):
        if self.api is None:
            raise BridgeError("Für den direkten Weg über die API bitte zuerst im Fenster anmelden.", 409)
        if self.api_worker is None or not self.api_worker.is_alive():
            self.api_worker = ApiWorker(self.q, self.api)
            self.api_worker.start()
        self.api_worker.client = self.api
        return self.api_worker

    def _start(self, job, via):
        """Vorgang reservieren und den passenden Worker bereitstellen."""
        if via not in ("api", "chrome"):
            raise BridgeError(f"Unbekannter Weg: {via}")
        with self.lock:
            if self.busy:
                raise BridgeError("Es läuft bereits ein Vorgang – bitte warten oder „Stopp“.", 409)
            self.busy, self.job = True, job
        try:
            if via == "chrome" and not playwright_available():
                raise BridgeError("Für den Weg über Chrome fehlt das Python-Paket „playwright“ "
                                  "(pip install playwright). Der direkte Weg über die API braucht es nicht.", 409)
            self.active = self._ensure_api_worker() if via == "api" else self._ensure_worker()
        except Exception:
            with self.lock:
                self.busy, self.job = False, None
            raise
        return self.active

    # ---------------------------------------------------------------- Anmeldung für die API
    def api_login(self, data):
        user, password = str(data.get("user") or "").strip(), str(data.get("password") or "")
        if not user or not password:
            raise BridgeError("Bitte E-Mail und Passwort eingeben.")
        if self.busy:
            raise BridgeError("Es läuft gerade ein Vorgang – bitte warten.", 409)
        client = ApiClient(user, password, self.api_url, self.files_url)
        try:
            client.login()
        except ApiError as e:
            raise BridgeError(str(e), 401 if isinstance(e, LoginRejected) else 502)
        self.api, self.api_saved = client, False
        self.credentials.clear()
        if data.get("remember"):
            try:
                self.api_saved = self.credentials.save(user, password)
            except OSError as e:
                self.log(f"Die Anmeldung konnte nicht gespeichert werden: {e}", "warn")
        self.log("Für die API angemeldet ✓", "ok")
        return {"ok": True, "saved": self.api_saved}

    def api_logout(self):
        if self.busy:
            raise BridgeError("Es läuft gerade ein Vorgang – bitte warten.", 409)
        self.credentials.clear()
        self.api, self.api_saved = None, False
        return {"ok": True}

    def _api_info(self):
        user = self.api.user if self.api else ""
        name, at, domain = user.partition("@")
        return {"host": urlparse(self.api_url).hostname, "logged_in": bool(self.api),
                "user": f"{name[:2]}…{at}{domain}" if user else "",
                "saved": self.api_saved, "can_save": self.credentials.can_save}

    # ---------------------------------------------------------------- API-Funktionen
    def info(self):
        exe = self.chrome()
        with self.lock:
            return {
                "app": "offer-bildtausch", "version": APP_VERSION, "base_url": self.base_url,
                "host": urlparse(self.base_url).hostname, "busy": self.busy, "job": self.job, "dry": self.dry,
                "status": self.status, "progress": self.progress, "results": list(self.results),
                "summary": self.summary, "next": self.ev_base + len(self.events),
                "fields": [{"key": f.key, "label": f.label, "file": f.file, "follows": f.follows,
                            "only_if_present": f.only_if_present} for f in IMAGE_FIELDS],
                "exts": list(IMAGE_EXTS),
                "api": self._api_info(), "playwright": playwright_available(),
                "chrome": {"found": bool(exe), "path": exe or "", "custom": self.settings.get("chrome", "")},
                "dirs": {"app": str(APP_DIR), "screens": str(SCREENSHOT_DIR), "log": str(LOG_FILE),
                         "batch": str(self.batch_dir) if self.batch_dir else ""},
                "pid": os.getpid(), "uptime": int(time.time() - self.started),
            }

    def events_since(self, since):
        with self.lock:
            start = max(0, since - self.ev_base)
            return {"events": self.events[start:], "next": self.ev_base + len(self.events), "busy": self.busy,
                    "job": self.job, "status": self.status, "progress": self.progress, "summary": self.summary,
                    "lost": since < self.ev_base}

    def store_file(self, batch, name, data: bytes):
        if not re.fullmatch(r"[\w\-]{6,80}", batch or ""):
            raise BridgeError("Ungültige Übergabe-Kennung.")
        name = safe_name(name)
        if Path(name).suffix.lower() not in IMAGE_EXTS:
            raise BridgeError(f"Dateityp nicht erlaubt: {name} (erlaubt: {', '.join(IMAGE_EXTS)})")
        if not data:
            raise BridgeError(f"Leere Datei: {name}")
        folder = TRANSFER_DIR / batch
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
        return {"name": name, "size": len(data)}

    def run(self, data):
        batch = str(data.get("batch") or "")
        folder = TRANSFER_DIR / batch
        if not re.fullmatch(r"[\w\-]{6,80}", batch) or not folder.is_dir():
            raise BridgeError("Die Bilder dieses Auftrags fehlen – bitte erneut senden.")
        groups = []
        for g in data.get("groups") or []:
            raw_ids = g.get("ids") or []
            ids = parse_ids(" ".join(map(str, raw_ids)) if isinstance(raw_ids, list) else str(raw_ids))
            files = {}
            for key, fname in (g.get("files") or {}).items():
                if key not in FIELD_BY_KEY:
                    raise BridgeError(f"Unbekanntes Bildfeld: {key}")
                p = folder / safe_name(fname)
                if not p.is_file():
                    raise BridgeError(f"Bild fehlt in der Übergabe: {fname}")
                files[key] = str(p)
            oip = [k for k in (g.get("only_if_present") or []) if k in files]
            if ids and files:
                groups.append({"label": str(g.get("label") or "")[:80], "ids": ids, "files": files,
                               "only_if_present": oip})
        if not groups:
            raise BridgeError("Keine Offer-IDs oder keine Bilder im Auftrag.")
        dry = bool(data.get("dry_run"))
        via = str(data.get("via") or "chrome")
        worker = self._start("run", via)
        with self.lock:
            self.dry, self.results, self.summary, self.batch_dir = dry, [], None, folder
            self.progress = {"value": 0, "max": sum(len(g["ids"]) for g in groups)}
            self.status = {"text": "Auftrag gestartet – " + ("Anmeldung an der API …" if via == "api"
                                                             else "Chrome wird vorbereitet …"), "level": "info"}
            meta = data.get("meta") or {}
            self._add("start", "Auftrag aus dem Banner-Set-Generator"
                      + (f" – Projekt „{meta.get('project')}“" if meta.get("project") else "")
                      + (" – direkt über die API" if via == "api" else " – über Chrome"), "head")
        worker.submit("batch", groups=groups, dry_run=dry)
        return {"ok": True, "offers": sum(len(g["ids"]) for g in groups), "groups": len(groups)}

    def login(self, data):
        first = parse_ids(str(data.get("first_id") or ""))
        via = str(data.get("via") or "chrome")
        worker = self._start("login", via)
        with self.lock:
            self.status = {"text": "Anmeldung wird geprüft …" if via == "api" else "Chrome wird geöffnet …",
                           "level": "info"}
        worker.submit("login", first_id=first[0] if first else None)
        return {"ok": True}

    def stop(self):
        if self.active and self.busy:
            self.active.stop_event.set()
            self.log("Stopp angefordert – ein laufendes Offer wird noch sauber abgeschlossen.", "warn")
        return {"ok": True}

    def set_chrome(self, data):
        path = str(data.get("path") or "").strip().strip('"')
        if path and not Path(path).is_file():
            raise BridgeError(f"Datei nicht gefunden: {path}")
        self.settings["chrome"] = path
        self._save_settings()
        return {"ok": True, "found": bool(self.chrome())}

    def open_dir(self, data):
        which = data.get("which") or "app"
        path = {"app": APP_DIR, "screens": SCREENSHOT_DIR, "batch": self.batch_dir or TRANSFER_DIR}.get(which, APP_DIR)
        open_folder(Path(path))
        return {"ok": True, "path": str(path)}

    def close_workers(self):
        """Beenden: ein laufendes Offer wird noch abgeschlossen (höchstens 15 s warten)."""
        for w in (self.api_worker, self.worker):
            if w and w.is_alive():
                w.shutdown()
                w.join(timeout=15)

    def shutdown(self):
        def later():
            time.sleep(0.3)
            self.close_workers()
            if self.httpd:
                self.httpd.shutdown()
        threading.Thread(target=later, daemon=True).start()
        return {"ok": True}


class BridgeHandler(http.server.BaseHTTPRequestHandler):
    """Lokale Schnittstelle. Angenommen werden nur Anfragen an 127.0.0.1/localhost aus einer
    lokal geöffneten HTML-Datei (Origin „null“) – Webseiten aus dem Internet werden abgewiesen."""
    bridge: Bridge = None
    server_version = "OfferBildtausch/" + APP_VERSION

    def log_message(self, fmt, *args):          # keine Zugriffsprotokolle in der Konsole
        pass

    def _allowed(self) -> bool:
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").lower()
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = self.headers.get("Origin")
        return origin in (None, "null", f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise BridgeError("Datei zu groß.", 413)
        return self.rfile.read(n) if n > 0 else b""

    def _dispatch(self, method):
        if not self._allowed():
            return self._json(403, {"error": "Zugriff nur aus dem lokal geöffneten Banner-Set-Generator."})
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        b = self.bridge
        try:
            if method == "GET" and u.path == "/api/status":
                return self._json(200, b.info())
            if method == "GET" and u.path == "/api/events":
                return self._json(200, b.events_since(int((qs.get("since") or ["0"])[0] or 0)))
            if method == "PUT" and u.path == "/api/file":
                res = b.store_file((qs.get("batch") or [""])[0], (qs.get("name") or [""])[0], self._body())
                return self._json(200, res)
            if method == "POST":
                raw = self._body()
                data = json.loads(raw.decode("utf-8")) if raw else {}
                routes = {"/api/run": lambda: b.run(data), "/api/login": lambda: b.login(data),
                          "/api/api-login": lambda: b.api_login(data), "/api/api-logout": b.api_logout,
                          "/api/stop": b.stop, "/api/chrome": lambda: b.set_chrome(data),
                          "/api/open": lambda: b.open_dir(data), "/api/shutdown": b.shutdown}
                if u.path in routes:
                    return self._json(200, routes[u.path]())
            return self._json(404, {"error": "Unbekannte Adresse"})
        except BridgeError as e:
            return self._json(e.code, {"error": str(e)})
        except json.JSONDecodeError:
            return self._json(400, {"error": "Ungültige Anfrage"})
        except Exception as e:
            b.log(f"Fehler in der Schnittstelle: {e}", "error")
            b.log(traceback.format_exc(), "debug")
            return self._json(500, {"error": f"Interner Fehler: {e}"})

    def do_OPTIONS(self):
        if not self._allowed():
            return self._json(403, {"error": "forbidden"})
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")


def bridge_running(port=SERVER_PORT) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/status", timeout=2) as r:
            return json.loads(r.read().decode("utf-8")).get("app") == "offer-bildtausch"
    except Exception:
        return False


def register_protocol(script: Path):
    """Windows: Link „bsg-bildtausch:“ für den aktuellen Benutzer anmelden (keine Adminrechte nötig),
    damit der Banner-Set-Generator den Dienst per Klick starten kann."""
    if sys.platform != "win32":
        return False
    import winreg
    exe = Path(sys.executable)
    runner = exe.with_name("pythonw.exe") if exe.with_name("pythonw.exe").is_file() else exe
    cmd = f'"{runner}" "{script}" --server'
    base = rf"Software\Classes\{PROTOCOL}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:Banner-Tool Bildtausch-Dienst")
        winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    return True


def unregister_protocol():
    if sys.platform != "win32":
        return False
    import winreg
    base = rf"Software\Classes\{PROTOCOL}"
    for sub in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, base + sub)
        except OSError:
            pass
    return True


def playwright_available() -> bool:
    import importlib.util
    return importlib.util.find_spec("playwright") is not None


def notify(title, text):
    """Meldung zeigen – auch ohne Konsole (pythonw)."""
    print(f"{title}: {text}")
    if tk is not None:
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(title, text, parent=r)
            r.destroy()
        except Exception:
            pass


def run_server(args):
    if bridge_running(args.port):
        print(f"Der Bildtausch-Dienst läuft bereits (http://127.0.0.1:{args.port}).")
        return
    if not playwright_available() and Credentials(CREDENTIALS_FILE).load() is None:
        # Nur der Weg über Chrome braucht Playwright – der Dienst startet auch ohne.
        if tk is None:
            print("Hinweis: Für den Weg über Chrome fehlt das Python-Paket „playwright“ (pip install playwright).")
        else:
            r = tk.Tk()
            r.withdraw()
            ensure_playwright(r)
            r.destroy()
    try:
        register_protocol(Path(__file__).resolve())
    except Exception:
        pass
    bridge = Bridge(args.base_url, headless=args.headless, profile_dir=Path(args.profile),
                    chrome_path=args.chrome, port=args.port, api_url=args.api_url, files_url=args.files_url)
    try:
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), BridgeHandler)
    except OSError as e:
        notify("Bildtausch-Dienst", f"Der Dienst konnte nicht starten – Port {args.port} ist belegt ({e}).")
        return
    httpd.daemon_threads = True
    BridgeHandler.bridge = bridge
    bridge.httpd = httpd
    bridge.log(f"Bildtausch-Dienst {APP_VERSION} gestartet (Port {args.port}, Backend {bridge.base_url}).")
    print(f"Bildtausch-Dienst läuft auf http://127.0.0.1:{args.port} – Steuerung im Banner-Set-Generator "
          f"(„Ins Backend“). Beenden mit Strg+C oder im Browser über „Dienst beenden“.")
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close_workers()
        bridge.log("Bildtausch-Dienst beendet.")


# =============================================================================
# Start
# =============================================================================
def ensure_playwright(root: tk.Tk) -> bool:
    import importlib
    try:
        importlib.import_module("playwright.sync_api")
        return True
    except ImportError:
        pass
    if not messagebox.askyesno("Playwright fehlt",
                               "Für die Browser-Steuerung wird das Python-Paket „playwright“ benötigt.\n\n"
                               "Jetzt automatisch installieren?\n(entspricht: pip install playwright)"):
        return False
    win = tk.Toplevel(root)
    win.title("Installation")
    ttk.Label(win, text="Playwright wird installiert … bitte warten.", padding=24).pack()
    win.update()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "playwright"],
                           capture_output=True, text=True, creationflags=flags)
    finally:
        win.destroy()
    if r.returncode == 0:
        importlib.invalidate_caches()
        try:
            importlib.import_module("playwright.sync_api")
            return True
        except ImportError:
            pass
    messagebox.showerror("Installation fehlgeschlagen",
                         "Bitte in der Eingabeaufforderung ausführen:\n\n    pip install playwright\n\n"
                         + (r.stdout + r.stderr)[-800:])
    return False


def main():
    ap = argparse.ArgumentParser(description="Offer-Bildtausch für admin.vorteile.net")
    ap.add_argument("--base-url", default=BASE_URL, help=argparse.SUPPRESS)
    ap.add_argument("--api-url", default=API_URL, help=argparse.SUPPRESS)
    ap.add_argument("--files-url", default=FILES_URL, help=argparse.SUPPRESS)
    ap.add_argument("--headless", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--profile", default=str(PROFILE_DIR), help=argparse.SUPPRESS)
    ap.add_argument("--chrome", default=None, help="Pfad zu chrome.exe (nur nötig, falls nicht automatisch gefunden)")
    ap.add_argument("--server", action="store_true",
                    help="ohne Fenster als Dienst starten – Steuerung im Banner-Set-Generator („Ins Backend“)")
    ap.add_argument("--port", type=int, default=SERVER_PORT, help=argparse.SUPPRESS)
    ap.add_argument("--unregister", action="store_true", help="den Link „bsg-bildtausch:“ wieder abmelden (Windows)")
    args = ap.parse_args()

    if args.unregister:
        unregister_protocol()
        print("Link „bsg-bildtausch:“ abgemeldet.")
        return
    if args.server:
        run_server(args)
        return
    if tk is None:
        print("Tkinter fehlt – das Fenster ist nicht verfügbar. Dienst-Modus: python offer_bildtausch.py --server")
        return

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)   # scharfe Schrift auf HiDPI-Bildschirmen
        except Exception:
            pass

    root = tk.Tk()
    root.withdraw()
    if not ensure_playwright(root):
        root.destroy()
        return
    root.deiconify()
    App(root, args.base_url, headless=args.headless, profile_dir=Path(args.profile), chrome_path=args.chrome)
    root.mainloop()


if __name__ == "__main__":
    main()
