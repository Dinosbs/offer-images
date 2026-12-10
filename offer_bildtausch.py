#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offer-Bildtausch für admin.vorteile.net
=======================================

Ersetzt in mehreren Offers die Bilder im Reiter „Featured Images“, direkt über die API des
Backends (api.vorteile.net). Ein Browser wird nicht mehr gebraucht.

    01 T3.jpg             ->  Feature T3 (Small)              imageFeatureSmallName
    02 T2.jpg             ->  Feature T2 (Medium)             imageFeatureMediumName
    03 T1.jpg             ->  Feature T1 (Large)              imageFeatureLargeName
    04 T1 Logo.jpg        ->  Feature T1 with Logo (Large)    imageFeatureT1Name
    05 Offer Details.jpg  ->  Offer Details Page              imageOfferDetailsName
    06 T4.jpg             ->  Feature T4 (Medium)             imageFeatureT4Name
    06 T4 EN.jpg          ->  Feature T4 EN (Medium)          imageFeatureT4EnglishName
                              optional. Ohne eigenes EN-Bild wird das T4-Bild übernommen, aber nur
                              bei Offers, die dort schon ein Bild haben. Ein eigenes EN-Bild (Ordner
                              oder „Datei …“) wird immer gesetzt.

Die Bilder werden automatisch im gewählten Ordner gesucht. Alternativ (oder zusätzlich) kann
man je Bildformat über „Datei …“ ein beliebiges Bild auswählen; das hat dann Vorrang.
Ersetzt werden nur die angehakten Bildformate (z. B. nur Feature T1).

Ablauf je Offer:
    1. GET  /offer/offer/<ID>             aktuellen Stand frisch lesen
    2. POST /file/upload                  Bilder hochladen (je Bild und Feld einmal pro Lauf)
    3. Sicherung des alten Stands als JSON in %USERPROFILE%\\.offer_bildtausch\\sicherung
    4. PATCH /offer/offer/                {"original": <Stand>, "data": <Stand mit neuen Bildern>}
    5. GET  /offer/offer/<ID>             Kontrolle: Die Bildfelder müssen die neuen Pfade haben,
                                          alle anderen Felder müssen gleich geblieben sein.
                                          Sonst hält der Lauf an.
Alte Bilddateien werden nicht gelöscht: Andere Offers (z. B. Kopien) können dieselbe Datei nutzen.

Anmeldung:
    Einmal E-Mail und Passwort wie bei admin.vorteile.net eingeben. Sie werden verschlüsselt
    abgelegt (Windows: Windows-Datenschutz/DPAPI in %USERPROFILE%\\.offer_bildtausch\\zugang.dat,
    nur der eigene Windows-Benutzer kann sie lesen; Mac/Linux: Schlüsselbund über das Paket
    „keyring“). Das Skript holt sich damit selbst einen Token und meldet sich neu an, wenn er
    abläuft. Passwort und Token werden nie protokolliert.

Voraussetzung:
    Python 3.8 oder neuer. Keine Zusatzpakete.

Start:
    python offer_bildtausch.py              eigenes Fenster
    python offer_bildtausch.py --server     Hintergrund-Dienst für den Banner-Set-Generator
    python offer_bildtausch.py --zugang     Zugangsdaten in der Konsole hinterlegen bzw. ändern

Steuerung aus dem Banner-Set-Generator (--server):
    Das Skript läuft ohne Fenster im Hintergrund und nimmt Aufträge über eine lokale
    Schnittstelle an (nur auf diesem Rechner erreichbar: http://127.0.0.1:47815).
    Im Banner-Set-Generator öffnet „Ins Backend“ ein Fenster mit denselben Einstellungen
    wie hier (Anmeldung, Bildfelder, Offer-IDs, Testlauf, Stopp, Protokoll). Die Bilder
    kommen direkt aus dem Set in Zielauflösung, ohne Export und ohne Ordner.
    Am einfachsten startet „Banner-Tool starten.bat“ Dienst und Tool zusammen.
    Unter Windows meldet sich der Dienst außerdem als Link „bsg-bildtausch:“ an, damit
    der Browser ihn später per Klick auf „Dienst starten“ selbst starten kann
    (abmelden: python offer_bildtausch.py --unregister).
"""
from __future__ import annotations

import argparse
import base64
import copy
import http.client
import http.server
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter import font as tkfont
    from tkinter.scrolledtext import ScrolledText
except ImportError:          # Python ohne Tk: nur der Dienst-Modus (--server) ist nutzbar
    tk = None

APP_VERSION = "3.0"

# =============================================================================
# Einstellungen – hier anpassen, falls sich das Backend ändert
# =============================================================================
API_URL = "https://api.vorteile.net"
ADMIN_URL = "https://admin.vorteile.net"        # nur für Links ins Backend
EDIT_PATH = "/offer/edit/{id}"
OFFER_GET = "/offer/offer/{id}"
OFFER_PATCH = "/offer/offer/"                   # bei Offers steht die ID nicht im Pfad, sondern in data/original
OFFER_VALIDATE = ("/offer/offer/validate/{id}", "/offer/offer/validate/")   # prüft, ohne zu speichern
UPLOAD_PATH = "/file/upload"
UPLOAD_ENTITY = "offerOffer"                    # entityName für /file/upload
MEDIA_URL = "https://s3-eu-west-1.amazonaws.com/vorteile/"

HEADERS = {
    "Interface": "admin.vorteile.net", "employer": "1", "domain": ".vorteile.net",
    "Accept": "application/json", "Origin": ADMIN_URL, "Referer": ADMIN_URL + "/",
    "User-Agent": f"Mozilla/5.0 OfferBildtausch/{APP_VERSION}",   # ohne User-Agent blockt die Firewall
}

# Felder, die beim Speichern nicht mitgeschickt werden (verwaltet der Server selbst)
OFFER_SKIP = ("createdAt", "updatedAt", "author")
# Beziehungen gehen als ID an den Server (brand: 12 statt {"id": 12, "name": …}), wie in der Oberfläche
RELATIONS_AS_ID = True
# Felder, die sich beim Speichern ändern dürfen, ohne dass die Kontrolle Alarm schlägt
VERIFY_IGNORE = ("updatedAt", "author")


@dataclass(frozen=True)
class ImageField:
    key: str                      # interner Schlüssel (wie im Banner-Set-Generator)
    label: str                    # Feldbeschriftung in der Admin-Oberfläche
    file: str                     # erwarteter Dateiname ohne Endung
    api: str                      # Feldname in der API (GET/PATCH und fieldName beim Upload)
    follows: str = ""             # ohne eigenes Bild: dasselbe Bild wie dieses Feld verwenden
    only_if_present: bool = False  # beim Übernehmen (follows) nur ersetzen, wo schon ein Bild ist;
                                   # ein eigenes Bild (Datei … / Ordner) wird immer gesetzt


# Reihenfolge = Reihenfolge in der Oberfläche. Weitere Felder lassen sich einfach ergänzen, z. B.:
#   ImageField("t3_en", "Feature T3 EN (Small)", "01 T3 EN", "imageFeatureSmallEnglishName",
#              follows="t3", only_if_present=True)
IMAGE_FIELDS = (
    ImageField("t3", "Feature T3 (Small)", "01 T3", "imageFeatureSmallName"),
    ImageField("t2", "Feature T2 (Medium)", "02 T2", "imageFeatureMediumName"),
    ImageField("t1", "Feature T1 (Large)", "03 T1", "imageFeatureLargeName"),
    ImageField("t1_logo", "Feature T1 with Logo (Large)", "04 T1 Logo", "imageFeatureT1Name"),
    ImageField("details", "Offer Details Page", "05 Offer Details", "imageOfferDetailsName"),
    ImageField("t4", "Feature T4 (Medium)", "06 T4", "imageFeatureT4Name"),
    ImageField("t4_en", "Feature T4 EN (Medium)", "06 T4 EN", "imageFeatureT4EnglishName",
               follows="t4", only_if_present=True),
)
FIELD_BY_KEY = {f.key: f for f in IMAGE_FIELDS}
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".svg")   # erlaubt laut Backend: JPEG, JPG, PNG, SVG

APP_DIR = Path.home() / ".offer_bildtausch"
SETTINGS_FILE = APP_DIR / "einstellungen.json"
LOG_FILE = APP_DIR / "protokoll.log"
BACKUP_DIR = APP_DIR / "sicherung"              # Stand jedes Offers vor dem Speichern (JSON)
CRED_FILE = APP_DIR / "zugang.dat"

TIMEOUT = 60          # Sekunden je Anfrage
UPLOAD_TIMEOUT = 180  # Sekunden je Bild-Upload
TRIES = 3             # Versuche bei Verbindungs- und Serverfehlern (nicht beim Speichern)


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


def file_part(value) -> str:
    """Lesbarer Dateiname aus einem Bildpfad (ohne vorangestellten Hash)."""
    if not has_image(value):
        return "kein Bild"
    name = str(value).split("?", 1)[0].rsplit("/", 1)[-1]
    return re.sub(r"^[0-9a-f]{16,}-", "", name)


def has_image(value) -> bool:
    """Ist im Bildfeld ein Bild gesetzt? Leer oder ein Pfad, der auf „/“ endet, heißt: kein Bild."""
    return isinstance(value, str) and bool(value.strip()) and not value.strip().endswith("/")


def human_size(n: int) -> str:
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


def image_type(path) -> str | None:
    """MIME-Typ anhand des Dateiinhalts (JPEG, PNG, SVG) oder None."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return None
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    text = head.lstrip(b"\xef\xbb\xbf").lstrip().lower()
    if text.startswith(b"<svg") or (text.startswith(b"<") and b"<svg" in text):
        return "image/svg+xml"
    return None


def upload_name(path: Path, mime: str) -> str:
    """Dateiname für den Upload – mit der Endung, die zum Inhalt passt."""
    ext = {"image/jpeg": (".jpg", ".jpeg"), "image/png": (".png",), "image/svg+xml": (".svg",)}[mime]
    name = path.name if path.suffix.lower() in ext else path.stem + ext[0]
    return re.sub(r'["\r\n\\]', "_", name)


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


def write_log(text: str):
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except OSError:
        pass


# =============================================================================
# Zugangsdaten – verschlüsselt ablegen (wie im Flyer Generator und im NL-Tool)
# =============================================================================
_CRED_PURPOSE = b"offer-bildtausch/zugang/v1"   # bindet die DPAPI-Verschlüsselung an dieses Tool
KEYRING_SERVICE = "offer-bildtausch-backend"    # Name im Schlüsselbund (Mac/Linux)
ENV_USER, ENV_PASS = "VORTEILE_USER", "VORTEILE_PASS"   # Ausweichlösung ohne gespeicherte Daten
CRED_HINT = ("Wird verschlüsselt auf diesem PC gespeichert (Windows-Datenschutz) – nur dein "
             "Windows-Benutzer kann es lesen.") if sys.platform == "win32" else \
            "Wird im Schlüsselbund des Systems gespeichert."


class CredError(Exception):
    pass


def _dpapi(data: bytes, decrypt: bool) -> bytes:
    """Windows-Datenschutz (CryptProtectData / CryptUnprotectData) – nur für den angemeldeten Windows-Benutzer."""
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b: bytes):
        buf = ctypes.create_string_buffer(b, len(b))            # muss leben, solange der BLOB benutzt wird
        return BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    fn = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    fn.argtypes = [ctypes.POINTER(BLOB), ctypes.c_void_p if decrypt else wintypes.LPCWSTR,
                   ctypes.POINTER(BLOB), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(BLOB)]
    fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    (inp, _b1), (purpose, _b2), out = blob(data), blob(_CRED_PURPOSE), BLOB()
    if not fn(ctypes.byref(inp), None, ctypes.byref(purpose), None, None, 0x01, ctypes.byref(out)):
        raise CredError("Windows konnte die Zugangsdaten nicht " + (
            "entschlüsseln – sie wurden unter einem anderen Windows-Benutzer oder auf einem anderen PC "
            "gespeichert. Bitte neu eingeben." if decrypt else "verschlüsseln."))
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def _keyring():
    try:
        import keyring
        return keyring
    except ImportError:
        raise CredError("Auf Mac/Linux werden die Zugangsdaten im Schlüsselbund abgelegt – dafür bitte einmal "
                        "installieren:  pip install keyring") from None


def _cred_raw() -> dict:
    try:
        d = json.loads(CRED_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise CredError(f"{CRED_FILE.name} ist beschädigt – bitte die Zugangsdaten neu eingeben.") from None


def cred_store(user: str, password: str) -> str:
    """Zugangsdaten verschlüsselt ablegen → Art der Ablage."""
    user = (user or "").strip()
    if not user or not password:
        raise CredError("E-Mail und Passwort dürfen nicht leer sein.")
    APP_DIR.mkdir(parents=True, exist_ok=True)
    d = {"_hinweis": "Zugangsdaten zum Backend – verschlüsselt. Nicht weitergeben.", "art": ""}
    if sys.platform == "win32":
        plain = json.dumps({"benutzer": user, "passwort": password}, ensure_ascii=False).encode("utf-8")
        d.update(art="dpapi", daten=base64.b64encode(_dpapi(plain, False)).decode("ascii"))
    else:
        _keyring().set_password(KEYRING_SERVICE, user, password)
        d.update(art="keyring", benutzer=user)
    tmp = CRED_FILE.with_name(CRED_FILE.name + ".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        tmp.chmod(0o600)
    except OSError:
        pass
    tmp.replace(CRED_FILE)
    _cred_cache.clear()
    return d["art"]


def cred_load() -> tuple[str, str]:
    """→ (E-Mail, Passwort). Wirft CredError, wenn nichts hinterlegt oder nicht lesbar ist."""
    d = _cred_raw()
    if d.get("art") == "dpapi":
        if sys.platform != "win32":
            raise CredError("Die Zugangsdaten wurden unter Windows gespeichert und sind hier nicht lesbar.")
        try:
            plain = json.loads(_dpapi(base64.b64decode(d.get("daten") or ""), True).decode("utf-8"))
        except CredError:
            raise
        except Exception:
            raise CredError(f"{CRED_FILE.name} ist beschädigt – bitte die Zugangsdaten neu eingeben.") from None
        user, pw = str(plain.get("benutzer") or ""), str(plain.get("passwort") or "")
        if user and pw:
            return user, pw
    elif d.get("art") == "keyring" and d.get("benutzer"):
        pw = _keyring().get_password(KEYRING_SERVICE, d["benutzer"])
        if pw:
            return d["benutzer"], pw
        raise CredError("Im Schlüsselbund steht kein Passwort mehr – bitte die Zugangsdaten neu eingeben.")
    if os.environ.get(ENV_USER) and os.environ.get(ENV_PASS):
        return os.environ[ENV_USER], os.environ[ENV_PASS]
    raise CredError("Es sind keine Zugangsdaten hinterlegt – bitte E-Mail und Passwort eingeben.")


def cred_delete() -> bool:
    try:
        d = _cred_raw()
    except CredError:
        d = {}
    if d.get("art") == "keyring" and d.get("benutzer"):
        try:
            _keyring().delete_password(KEYRING_SERVICE, d["benutzer"])
        except Exception:
            pass
    _cred_cache.clear()
    try:
        CRED_FILE.unlink()
        return True
    except OSError:
        return False


_cred_cache: dict = {}


def cred_info() -> dict:
    """{"stored", "user", "source", "error"} – ohne Passwort. Zwischengespeichert, solange sich die Datei
    nicht ändert (wird vom Browser regelmäßig abgefragt)."""
    try:
        st = CRED_FILE.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    key = (key, bool(os.environ.get(ENV_USER) and os.environ.get(ENV_PASS)))
    if _cred_cache.get("key") == key:
        return dict(_cred_cache["info"])
    info = {"stored": False, "user": "", "source": "", "error": ""}
    try:
        user, _ = cred_load()
        src = _cred_raw().get("art") or "umgebung"
        info.update(stored=True, user=user, source=src)
    except CredError as e:
        if CRED_FILE.exists():
            info["error"] = str(e)
    except Exception as e:                                          # z. B. Schlüsselbund nicht erreichbar
        info["error"] = str(e)
    _cred_cache.update(key=key, info=info)
    return dict(info)


# =============================================================================
# API-Zugriff (nur Standardbibliothek)
# =============================================================================
class ApiError(Exception):
    def __init__(self, msg, status=None, data=None):
        super().__init__(msg)
        self.status = status         # None = keine Verbindung
        self.data = data


class LoginError(Exception):
    pass


def server_message(data) -> str:
    """Fehlermeldung des Servers in Kurzform."""
    if isinstance(data, dict):
        parts = [str(data[k]) for k in ("message", "error", "error_description", "detail", "title")
                 if data.get(k) not in (None, "", [], {})]
        if not parts and data.get("errors"):
            parts.append(json.dumps(data["errors"], ensure_ascii=False))
        text = " – ".join(dict.fromkeys(parts))
    elif isinstance(data, (list, tuple)):
        text = "; ".join(map(str, data))
    else:
        text = re.sub(r"<[^>]+>", " ", str(data or ""))
    return re.sub(r"\s+", " ", text).strip()[:300]


def encode_multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    boundary = "----OfferBildtausch" + uuid.uuid4().hex
    out = io.BytesIO()
    for name, value in fields.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
                  .encode("utf-8"))
    for name, (filename, content, mime) in files.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                  f'Content-Type: {mime}\r\n\r\n'.encode("utf-8"))
        out.write(content)
        out.write(b"\r\n")
    out.write(f"--{boundary}--\r\n".encode("ascii"))
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


def _parse(raw: bytes):
    if not raw or not raw.strip():
        return None
    text = raw.decode("utf-8", "replace")
    try:
        return json.loads(text)
    except ValueError:
        return text


class Backend:
    """Anmeldung und Anfragen an api.vorteile.net. Der Token liegt nur im Speicher."""

    def __init__(self, api: str = API_URL):
        self.api = api.rstrip("/")
        self.token = None
        self.user = ""
        self._creds = None               # (E-Mail, Passwort) für die erneute Anmeldung – nur im Speicher
        self._opener = urllib.request.build_opener()     # nutzt die Proxy-Einstellungen des Systems

    def forget(self):
        self.token, self.user, self._creds = None, "", None

    def _send(self, method, path, body=None, *, fields=None, files=None, auth=True, timeout=TIMEOUT):
        headers = dict(HEADERS)
        if auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if files is not None:
            data, headers["Content-Type"] = encode_multipart(fields or {}, files)
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode("utf-8"), "application/json"
        req = urllib.request.Request(self.api + path, data=data, method=method, headers=headers)
        try:
            with self._opener.open(req, timeout=timeout) as r:
                return r.status, _parse(r.read())
        except urllib.error.HTTPError as e:
            try:
                raw = e.read()
            except Exception:
                raw = b""
            return e.code, _parse(raw)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:   # Timeout, Abbruch, Proxy …
            reason = getattr(e, "reason", None) or e
            raise ApiError(f"Keine Verbindung zum Backend ({reason})", None) from None

    def login(self, user: str | None = None, password: str | None = None):
        """Anmelden. Ohne Angaben mit den gespeicherten Zugangsdaten (wirft CredError, wenn keine da sind)."""
        if user is None:
            user, password = cred_load()
        st, data = self._send("POST", "/token", {"grant_type": "password", "username": user,
                                                 "password": password}, auth=False)
        msg = server_message(data)
        if password:
            msg = msg.replace(password, "***")
        if st == 200 and isinstance(data, dict):
            token = data.get("token") or data.get("access_token")
            if not token:
                raise LoginError("Die Anmeldung hat keinen Token geliefert.")
            self.token, self.user, self._creds = token, user, (user, password)
            return data
        if st in (400, 401, 403):
            raise LoginError(f"Anmeldung abgelehnt – E-Mail oder Passwort falsch? (HTTP {st}"
                             + (f": {msg})" if msg else ")"))
        raise ApiError(f"Anmeldung nicht möglich (HTTP {st}{': ' + msg if msg else ''})", st, data)

    def _relogin(self):
        if self._creds:
            self.login(*self._creds)
        else:
            self.login()

    def call(self, method, path, body=None, *, fields=None, files=None, retry=True, timeout=TIMEOUT):
        """Anfrage mit Anmeldung. Bei 401 einmal neu anmelden; bei Verbindungs-/Serverfehlern
        (nur mit retry=True) bis zu TRIES Versuche. Gibt die Antwort zurück oder wirft ApiError."""
        if not self.token:
            self._relogin()
        tries = TRIES if retry else 1
        attempt, relogged = 0, False
        while True:
            attempt += 1
            try:
                st, data = self._send(method, path, body, fields=fields, files=files, timeout=timeout)
            except ApiError:
                if attempt < tries:
                    time.sleep(2 * attempt)
                    continue
                raise
            if st == 401 and not relogged:                 # Token abgelaufen: neu anmelden, wiederholen
                relogged = True
                attempt -= 1
                self._relogin()
                continue
            if (st == 429 or st >= 500) and attempt < tries:
                time.sleep(2 * attempt)
                continue
            if 200 <= st < 300:
                return data
            msg = server_message(data)
            raise ApiError(f"HTTP {st}" + (f": {msg}" if msg else ""), st, data)


# =============================================================================
# Offer-Daten: Speicherform, Kontrolle, Sicherung
# =============================================================================
def unwrap(data):
    """Einzelobjekte kommen meist direkt, manchmal unter „data“."""
    if isinstance(data, dict) and isinstance(data.get("data"), dict) and "id" not in data:
        return data["data"]
    return data


def offer_title(d: dict) -> str:
    for k in ("title", "name", "titleDe"):
        v = d.get(k)
        if isinstance(v, dict):
            v = v.get("DE") or v.get("de") or next((x for x in v.values() if x), "")
        if v:
            return str(v).strip()
    return ""


def form_value(v):
    """Wert so, wie die Oberfläche ihn sendet: Beziehungen als ID."""
    if RELATIONS_AS_ID:
        if isinstance(v, dict) and "id" in v:
            return v["id"]
        if isinstance(v, list) and v and all(isinstance(x, dict) and "id" in x for x in v):
            return [x["id"] for x in v]
    return copy.deepcopy(v)


def build_data(original: dict, changes: dict) -> dict:
    """Neuer Stand = frisch gelesener Stand ohne Nur-Lese-Felder, nur die Bildfelder geändert."""
    data = {k: form_value(v) for k, v in original.items() if k not in OFFER_SKIP}
    data.update(changes)
    return data


def _norm(v):
    """Für den Vergleich: Listen von Objekten mit ID nach ID sortiert (Reihenfolge ist egal)."""
    if isinstance(v, list) and v and all(isinstance(x, dict) and "id" in x for x in v):
        v = sorted(v, key=lambda x: str(x.get("id")))
    return json.dumps(v, sort_keys=True, ensure_ascii=False, default=str)


def unexpected_changes(before: dict, after: dict, changed: set) -> list:
    """Felder, die sich geändert haben, obwohl nur `changed` geändert werden sollte."""
    bad = []
    for k in sorted(set(before) | set(after)):
        if k in changed or k in VERIFY_IGNORE:
            continue
        a, b = before.get(k), after.get(k)
        if _norm(a) == _norm(b):
            continue
        if a is None and b is False:        # Ja/Nein-Schalter: leer (null) wird beim Speichern zu „nein“
            continue
        bad.append(k)
    return bad


def same_path(a, b) -> bool:
    if not (isinstance(a, str) and isinstance(b, str)):
        return False
    a, b = a.strip().lstrip("/"), b.strip().lstrip("/")
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def backup_offer(oid, data) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    p = BACKUP_DIR / f"offer_{oid}_{datetime.now():%Y%m%d_%H%M%S}.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# =============================================================================
# Bildtausch (läuft in eigenem Thread)
# =============================================================================
class StopRequested(Exception):
    pass


class OfferError(Exception):
    pass


class RunHalted(Exception):
    """Etwas Unerwartetes ist passiert – der Lauf hält an, damit es geprüft werden kann."""


@dataclass
class OfferResult:
    offer_id: str
    name: str = ""
    ok: bool = False
    detail: str = ""
    group: str = ""              # z. B. Set-Name, wenn mehrere Sets in einem Lauf


class ApiWorker(threading.Thread):
    """Arbeitet die Aufträge nacheinander ab und meldet alles über die Queue `out`:
    ("log", text, level) · ("status", text, level) · ("progress", n, total) · ("attention",)
    ("login_state", ok, user, message) · ("result", dict) · ("job_done", kind, result)"""

    def __init__(self, out: queue.Queue, api_url: str = API_URL):
        super().__init__(daemon=True, name="api-worker")
        self.out = out
        self.api = Backend(api_url)
        self.jobs = queue.Queue()
        self.stop_event = threading.Event()
        self.uploads = {}                # (Datei, API-Feld) -> Pfad auf dem Server (je Lauf)

    # ---------------------------------------------------------------- Kommunikation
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

    def _check_stop(self):
        if self.stop_event.is_set():
            raise StopRequested()

    # ---------------------------------------------------------------- Hauptschleife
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
                elif kind == "logout":
                    self.api.forget()
                    self.out.put(("login_state", None, "", ""))
                    result = True
                elif kind == "batch":
                    result = self._job_batch(**kwargs)
            except StopRequested:
                self.log("Abgebrochen.", "warn")
                self.status("Abgebrochen.", "warn")
            except (CredError, LoginError) as e:
                self._login_failed(e)
            except ApiError as e:
                self.log(f"Fehler: {e}", "error")
                self.status(f"Fehler: {e}", "error")
            except Exception as e:
                self.log(f"Fehler: {e}", "error")
                self.log(traceback.format_exc(), "debug")
                self.status("Fehler – siehe Protokoll.", "error")
            finally:
                self.out.put(("job_done", kind, result))

    # ---------------------------------------------------------------- Anmeldung
    def _login_failed(self, e):
        self.api.forget()
        self.log(f"✗ Nicht angemeldet: {e}", "error")
        self.status("Nicht angemeldet – bitte E-Mail und Passwort für das Backend eingeben.", "error")
        self.out.put(("login_state", False, "", str(e)))
        self.out.put(("attention",))

    def _ensure_login(self):
        if self.api.token:
            return
        self.status("Anmeldung am Backend …")
        self.api.login()                                  # wirft CredError / LoginError / ApiError
        self.log(f"Angemeldet als {self.api.user} ✓", "ok")
        self.out.put(("login_state", True, self.api.user, ""))

    def _job_login(self, username=None, password=None, first_id=None):
        if username:
            self.status("Anmeldung wird geprüft …")
            self.api.login(username, password)
            where = cred_store(username, password)
            self.log(f"Angemeldet als {self.api.user} ✓ – Zugangsdaten gespeichert ("
                     + ("Windows-Datenschutz" if where == "dpapi" else "Schlüsselbund") + ").", "ok")
            self.out.put(("login_state", True, self.api.user, ""))
        else:
            self.api.forget()                             # wirklich neu anmelden, nicht nur den Token nehmen
            self._ensure_login()
        if first_id:
            d = self._get_offer(first_id)
            self.log(f"Offer {first_id} „{offer_title(d)}“ ist erreichbar.", "ok")
        self.status(f"Angemeldet als {self.api.user} ✓ – bereit.", "ok")
        return True

    # ---------------------------------------------------------------- Offer lesen und speichern
    def _get_offer(self, oid) -> dict:
        try:
            d = unwrap(self.api.call("GET", OFFER_GET.format(id=oid)))
        except ApiError as e:
            if e.status in (400, 404):
                raise OfferError(f"Offer nicht gefunden ({e})") from None
            if e.status == 403:
                raise OfferError("Keine Berechtigung, dieses Offer zu lesen (HTTP 403).") from None
            raise
        if not isinstance(d, dict) or str(d.get("id")) != str(oid):
            raise OfferError("Unerwartete Antwort beim Lesen des Offers.")
        return d

    def _validate(self, oid, original, data):
        """Prüfung durch den Server, ohne zu speichern → (ok: bool|None, Meldung)."""
        for tpl in OFFER_VALIDATE:
            try:
                res = self.api.call("POST", tpl.format(id=oid), {"original": original, "data": data}, retry=False)
            except ApiError as e:
                if e.status in (404, 405):
                    continue
                if e.status in (400, 409, 422):
                    return False, server_message(e.data) or str(e)
                if e.status is None or e.status >= 500:
                    return None, f"Server-Prüfung nicht möglich ({e})"
                raise
            errs = res.get("errors") or res.get("violations") if isinstance(res, dict) else None
            return (False, server_message(res)) if errs else (True, "")
        return None, "Prüfadresse nicht verfügbar"

    def _upload(self, path, f: ImageField) -> str:
        key = (str(path), f.api)
        if key in self.uploads:
            return self.uploads[key]
        p = Path(path)
        mime = image_type(p)
        if not mime:
            raise OfferError(f"{p.name} ist kein JPG-, PNG- oder SVG-Bild.")
        t0 = time.monotonic()
        try:
            res = self.api.call("POST", UPLOAD_PATH, fields={"entityName": UPLOAD_ENTITY, "fieldName": f.api},
                                files={"file": (upload_name(p, mime), p.read_bytes(), mime)}, timeout=UPLOAD_TIMEOUT)
        except ApiError as e:
            if e.status is None:
                raise
            raise OfferError(f"Upload von {p.name} fehlgeschlagen ({e})") from None
        new = res.get("file") if isinstance(res, dict) else None
        if not isinstance(new, str) or not has_image(new):
            raise OfferError(f"Upload von {p.name}: unerwartete Antwort ({server_message(res) or 'leer'})")
        self.uploads[key] = new
        self.log(f"   ↑ {p.name} hochgeladen für {f.label} ({time.monotonic() - t0:.1f} s)")
        return new

    def _patch(self, oid, original, changes):
        """Speichern. Hat jemand das Offer gerade geändert (Konflikt), einmal frisch lesen und neu aufsetzen.
        → (Stand vor dem Speichern, Sicherungsdatei, Verbindung unterbrochen?)"""
        for attempt in (1, 2):
            backup = backup_offer(oid, original)
            try:
                self.api.call("PATCH", OFFER_PATCH, {"original": original, "data": build_data(original, changes)},
                              retry=False)
                return original, backup, False
            except ApiError as e:
                if e.status is None:
                    # Unklar, ob gespeichert wurde – die Kontrolle danach entscheidet
                    self.log(f"   Verbindung beim Speichern unterbrochen ({e}) – prüfe, ob es gespeichert ist …", "warn")
                    return original, backup, True
                msg = server_message(e.data) or str(e)
                if e.status == 400 and re.search(r"cannot receive your updates|has updated the form", msg, re.I) \
                        and attempt == 1:
                    self.log("   Das Offer wurde gerade von jemand anderem geändert – lese es neu …", "warn")
                    original = self._get_offer(oid)
                    continue
                if e.status == 403:
                    raise OfferError("Keine Berechtigung, Offers zu speichern (HTTP 403).") from None
                raise OfferError(f"Backend hat das Speichern abgelehnt: {msg}") from None
        raise OfferError("Speichern nicht möglich (Konflikt).")

    # ---------------------------------------------------------------- ein Offer
    def _process_offer(self, oid, files: dict, dry_run: bool, only_if_present=()) -> OfferResult:
        original = self._get_offer(oid)
        name = offer_title(original)
        self.log(f"   Gelesen: „{name}“")
        fields = [f for f in IMAGE_FIELDS if f.key in files]
        missing = [f for f in fields if f.api not in original]
        if missing:
            present = sorted(k for k in original if k.lower().startswith("image"))
            raise OfferError("Bildfeld(er) nicht im Offer gefunden: "
                             + ", ".join(f"„{f.label}“ ({f.api})" for f in missing)
                             + (f". Vorhanden: {', '.join(present)}" if present else ""))

        # „Feature T4 EN“ mit übernommenem T4-Bild nur ersetzen, wo das Offer dort schon ein Bild hat
        skipped = [f for f in fields if f.key in only_if_present and not has_image(original.get(f.api))]
        for f in skipped:
            self.log(f"   {f.label}: hat kein Bild – {'würde übersprungen' if dry_run else 'übersprungen'}")
        fields = [f for f in fields if f not in skipped]
        note = f" ({', '.join(f.label for f in skipped)} leer – übersprungen)" if skipped else ""

        if dry_run:
            for f in fields:
                self.log(f"   {f.label}: aktuell {file_part(original.get(f.api))}  ←  {Path(files[f.key]).name}")
            ok, msg = self._validate(oid, original, build_data(original, {}))
            if ok is False:
                raise OfferError(f"Der Server würde das Speichern ablehnen: {msg}")
            if ok is None:
                self.log(f"   Hinweis: {msg}", "warn")
            self.log("   ✓ Alle Felder gefunden" + (", Server-Prüfung ok" if ok else "")
                     + " – Testlauf, nichts geändert.", "ok")
            return OfferResult(oid, name, True, "Testlauf: alle Felder gefunden" + note)
        if not fields:
            return OfferResult(oid, name, True, "nichts zu ersetzen" + note)

        # 1) Bilder hochladen (je Datei und Feld nur einmal pro Lauf) und vergleichen
        self._check_stop()
        new = {f.key: self._upload(files[f.key], f) for f in fields}
        changes = {f.api: new[f.key] for f in fields if not same_path(original.get(f.api), new[f.key])}
        for f in fields:
            if f.api not in changes:
                self.log(f"   ✓ {f.label}: war bereits dieses Bild", "ok")
        if not changes:
            return OfferResult(oid, name, True, "Bilder waren bereits aktuell" + note)

        # 2) Speichern
        self._check_stop()
        self.status(f"Offer {oid}: speichere …")
        before, backup, unsure = self._patch(oid, original, changes)

        # 3) Kontrolle: frisch lesen, Bildfelder neu, alles andere gleich
        self.status(f"Offer {oid}: prüfe …")
        after = self._get_offer(oid)
        bad = []
        for f in fields:
            if f.api not in changes:
                continue
            if same_path(after.get(f.api), new[f.key]):
                self.log(f"   ✓ {f.label}: ersetzt ({file_part(new[f.key])})", "ok")
            else:
                bad.append(f.label)
                self.log(f"   ✗ {f.label}: NICHT ersetzt (weiterhin {file_part(after.get(f.api))})", "error")
        if bad and unsure:
            raise OfferError("Speichern wegen Verbindungsabbruch unklar – nicht ersetzt: " + ", ".join(bad))
        other = unexpected_changes(before, after, set(changes))
        if other:
            raise RunHalted(f"Beim Speichern haben sich auch andere Felder geändert: {', '.join(other)}. "
                            f"Bitte das Offer im Backend prüfen. Stand vorher: {backup}")
        if bad:
            raise OfferError(f"{len(bad)} von {len(changes)} Bild(ern) nicht ersetzt: " + ", ".join(bad))
        kept = len(fields) - len(changes)
        return OfferResult(oid, name, True, f"{len(changes)} Bild(er) ersetzt"
                           + (f", {kept} waren schon aktuell" if kept else "") + note)

    # ---------------------------------------------------------------- Aufträge
    def _check_files(self, groups):
        for g in groups:
            for key, path in g["files"].items():
                p = Path(path)
                if not p.is_file():
                    raise OfferError(f"Bild nicht gefunden: {p}")
                if not image_type(p):
                    raise OfferError(f"{p.name} ({FIELD_BY_KEY[key].label}) ist kein JPG-, PNG- oder SVG-Bild.")

    def _job_batch(self, groups, dry_run=False):
        """Mehrere Aufträge nacheinander (z. B. ein Set je Bild, jedes mit eigenen Offer-IDs).
        groups: [{"label", "ids", "files": {key: pfad}, "only_if_present": [keys]}]"""
        total = sum(len(g["ids"]) for g in groups)
        results = []
        self.uploads = {}
        mode = "TESTLAUF – nichts wird hochgeladen oder gespeichert" if dry_run else "Bilder werden ersetzt"
        if len(groups) == 1:
            self.log(f"Start: {total} Offer(s), {len(groups[0]['files'])} Bild(er) – {mode}", "head")
        else:
            self.log(f"Start: {len(groups)} Sets, {total} Offer(s) – {mode}", "head")
        try:
            self._check_files(groups)
        except OfferError as e:
            self.log(f"✗ {e}", "error")
            self.status(f"Fehler: {e}", "error")
            return results
        self._ensure_login()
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
                halt = None
                try:
                    res = self._process_offer(oid, g["files"], dry_run, g.get("only_if_present") or [])
                except StopRequested:
                    self.log("   Gestoppt.", "warn")
                    stopped = True
                    break
                except OfferError as e:
                    res = OfferResult(oid, ok=False, detail=str(e))
                    self.log(f"   ✗ {e}", "error")
                except RunHalted as e:
                    res, halt = OfferResult(oid, ok=False, detail=str(e)), str(e)
                except (CredError, LoginError) as e:
                    res, halt = OfferResult(oid, ok=False, detail=f"Anmeldung: {e}"), None
                    self._login_failed(e)
                    stopped = True
                except ApiError as e:
                    res = OfferResult(oid, ok=False, detail=str(e))
                    if e.status is None:
                        halt = f"{e} – Internet/VPN prüfen und erneut starten."
                    else:
                        self.log(f"   ✗ {e}", "error")
                except Exception as e:
                    res = OfferResult(oid, ok=False, detail=f"Technischer Fehler: {str(e).strip().splitlines()[0]}")
                    self.log(f"   ✗ {res.detail}", "error")
                    self.log(traceback.format_exc(), "debug")
                res.group = g.get("label") or ""
                results.append(res)
                self.out.put(("result", asdict(res)))
                if halt:
                    self.log(f"LAUF ANGEHALTEN: {halt}", "error")
                    self.out.put(("attention",))
                    stopped = True
                if stopped:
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


# =============================================================================
# Oberfläche
# =============================================================================
class App:
    def __init__(self, root: tk.Tk, api_url: str = API_URL):
        self.root = root
        self.api_url = api_url.rstrip("/")
        self.q = queue.Queue()
        self.worker = None
        self.busy = False
        self.last_dry = False
        self.rows = {}
        self.found = {f.key: [] for f in IMAGE_FIELDS}
        self.manual = {}                        # key -> selbst gewählte Datei (nur für diese Sitzung)
        self._last_pick_dir = None
        self._login_failed_msg = ""             # Anmeldung fehlgeschlagen → nach dem Vorgang Dialog öffnen
        self._last_user = ""                    # zuletzt eingegebene E-Mail (für den erneuten Versuch)

        root.title(f"Offer-Bildtausch · {urlparse(self.api_url).hostname}")
        self._build()
        self._load_settings()
        self.scan()
        self._update_ids_info()
        self._refresh_cred()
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
        self.fam = fam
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
        ttk.Label(head, text=f"Featured Images ersetzen · {urlparse(self.api_url).hostname}",
                  style="Sub.TLabel").pack(side="left", padx=(12, 0), pady=(6, 0))
        self.btn_cred = ttk.Button(head, text="Zugangsdaten …", command=self.cred_dialog)
        self.btn_cred.pack(side="right")
        self.cred_lbl = ttk.Label(head, text="", style="Sub.TLabel")
        self.cred_lbl.pack(side="right", padx=(0, 10), pady=(2, 0))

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
        self.btn_login = ttk.Button(s4, text="Anmeldung prüfen", command=self.check_login)
        self.btn_login.grid(row=0, column=4, sticky="e")

        # Fortschritt & Status
        self.pb = ttk.Progressbar(main, mode="determinate")
        self.pb.grid(row=6, column=0, sticky="ew", pady=(10, 4))
        self.status_lbl = tk.Label(main, text="Bereit.", anchor="w", padx=8, pady=5,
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

        foot = ttk.Label(main, text=f"Protokoll & Sicherungen (Stand vor dem Speichern): {APP_DIR}",
                         style="Sub.TLabel", cursor="hand2")
        foot.grid(row=9, column=0, sticky="w", pady=(6, 0))
        foot.bind("<Button-1>", lambda e: open_folder(APP_DIR))

    # ---------------------------------------------------------------- Zugangsdaten
    def _refresh_cred(self):
        info = cred_info()
        if info["stored"]:
            self.cred_lbl.configure(text=f"Angemeldet wird als {info['user']}", foreground="#1b7f3b")
            if not self.busy:
                self._status("Bereit.")
        else:
            self.cred_lbl.configure(text="Keine Zugangsdaten hinterlegt", foreground="#c62828")
            if not self.busy:
                self._status("Bitte zuerst über „Zugangsdaten …“ E-Mail und Passwort für admin.vorteile.net "
                             "hinterlegen (einmalig).", "warn")
        return info

    def cred_dialog(self):
        if self.busy:
            return
        info = cred_info()
        win = tk.Toplevel(self.root)
        win.title("Zugang zum Backend")
        win.transient(self.root)
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=(18, 14, 18, 12))
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        ttk.Label(frm, text="E-Mail und Passwort wie bei admin.vorteile.net.", font=(self.fam, 10, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, text=CRED_HINT, style="Sub.TLabel", wraplength=400, justify="left").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        if info.get("error"):
            ttk.Label(frm, text=info["error"], foreground="#c62828", wraplength=400, justify="left").grid(
                row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))
        user_var, pw_var = tk.StringVar(value=self._last_user or info.get("user") or ""), tk.StringVar()
        ttk.Label(frm, text="E-Mail").grid(row=3, column=0, sticky="w", padx=(0, 10))
        e_user = ttk.Entry(frm, textvariable=user_var, width=38)
        e_user.grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(frm, text="Passwort").grid(row=4, column=0, sticky="w", padx=(0, 10))
        e_pw = ttk.Entry(frm, textvariable=pw_var, show="•", width=38)
        e_pw.grid(row=4, column=1, sticky="ew", pady=2)
        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(14, 0))

        def ok(_e=None):
            u, p = user_var.get().strip(), pw_var.get()
            if not u or not p:
                messagebox.showerror("Zugangsdaten", "Bitte E-Mail und Passwort eingeben.", parent=win)
                return
            pw_var.set("")
            self._last_user = u
            win.destroy()
            self._login(username=u, password=p)

        def remove():
            if messagebox.askyesno("Zugang entfernen", "Gespeicherte Zugangsdaten von diesem PC löschen?",
                                   parent=win):
                cred_delete()
                if self.worker and self.worker.is_alive():
                    self.worker.submit("logout")
                win.destroy()
                self._refresh_cred()
                self._log("Gespeicherte Zugangsdaten gelöscht.", "warn")

        ttk.Button(btns, text="Anmelden & speichern", style="Start.TButton", command=ok).pack(side="right")
        ttk.Button(btns, text="Abbrechen", command=win.destroy).pack(side="right", padx=(0, 8))
        if info["stored"] and info.get("source") in ("dpapi", "keyring"):
            ttk.Button(btns, text="Zugang entfernen", command=remove).pack(side="left")
        win.bind("<Return>", ok)
        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - win.winfo_reqheight()) // 3)
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        (e_pw if user_var.get() else e_user).focus_set()
        win.grab_set()

    def _login(self, **kwargs):
        if self.busy:
            return
        self._ensure_worker()
        self._set_busy(True)
        self._status("Anmeldung wird geprüft …")
        self.worker.submit("login", **kwargs)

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
        f = FIELD_BY_KEY[key]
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
    def _ensure_worker(self):
        if self.worker is None or not self.worker.is_alive():
            self.worker = ApiWorker(self.q, self.api_url)
            self.worker.start()

    def _set_busy(self, busy: bool):
        self.busy = busy
        for b in (self.btn_start, self.btn_login, self.btn_cred):
            b.state(["disabled"] if busy else ["!disabled"])
        self.btn_stop.state(["!disabled"] if busy else ["disabled"])

    def start(self):
        if self.busy:
            return
        if not cred_info()["stored"]:
            messagebox.showinfo("Zugangsdaten", "Bitte zuerst E-Mail und Passwort für admin.vorteile.net "
                                "hinterlegen.", parent=self.root)
            self.cred_dialog()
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
        self._ensure_worker()
        self.last_dry = dry
        self.pb.configure(maximum=len(ids), value=0)
        self._set_busy(True)
        self.worker.submit("batch", groups=[{"label": "", "ids": ids, "files": files, "only_if_present": cond}],
                           dry_run=dry)

    def check_login(self):
        if self.busy:
            return
        if not cred_info()["stored"]:
            self.cred_dialog()
            return
        ids = self._ids()
        self._login(first_id=ids[0] if ids else None)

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
                elif kind == "login_state":
                    self._login_failed_msg = msg[3] if msg[1] is False else ""
                elif kind == "job_done":
                    self._job_done(msg[1], msg[2])
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _job_done(self, kind, result):
        self._set_busy(False)
        if self._login_failed_msg:
            msg, self._login_failed_msg = self._login_failed_msg, ""
            self._refresh_cred()
            self._status("Nicht angemeldet – bitte E-Mail und Passwort prüfen.", "error")
            messagebox.showerror("Anmeldung", msg, parent=self.root)
            self.cred_dialog()
            return
        if kind in ("login", "logout"):
            info = cred_info()
            self.cred_lbl.configure(text=f"Angemeldet wird als {info['user']}" if info["stored"]
                                    else "Keine Zugangsdaten hinterlegt",
                                    foreground="#1b7f3b" if info["stored"] else "#c62828")
            return
        if kind != "batch" or not result:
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
        write_log(text)
        if level == "debug":            # technische Details nur in die Datei
            return
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", f"{datetime.now():%H:%M:%S}  {text}\n", (level,))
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

    def _save_settings(self):
        data = {
            "folder": self.folder_var.get().strip(),
            "ids": self.ids_text.get("1.0", "end").strip(),
            "fields": {k: (r["var"].get() if not r["cb"].instate(["disabled"]) else True)
                       for k, r in self.rows.items()},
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
SERVER_PORT = 47815                   # muss zum Banner-Set-Generator passen
PROTOCOL = "bsg-bildtausch"           # Link, mit dem der Browser den Dienst starten kann
TRANSFER_DIR = APP_DIR / "uebergabe"  # vom Browser übergebene Bilder (je Lauf ein Ordner)
KEEP_TRANSFERS = 30                   # so viele Übergabe-Ordner bleiben zur Nachverfolgung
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
    """Nimmt Aufträge aus dem Browser an und reicht sie an den ApiWorker weiter.
    Der Browser holt Status, Fortschritt, Protokoll und Ergebnisse regelmäßig ab."""

    def __init__(self, api_url=API_URL, port=SERVER_PORT):
        self.api_url = api_url.rstrip("/")
        self.port = port
        self.q = queue.Queue()
        self.worker = None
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
        self.login_ok = None             # Ergebnis der letzten Anmeldung: True / False / None (noch keine)
        self.login_msg = ""
        self.httpd = None
        self.started = time.time()
        threading.Thread(target=self._collect, daemon=True, name="bridge-collector").start()
        self._cleanup_transfers()

    def _cleanup_transfers(self):
        try:
            dirs = sorted((p for p in TRANSFER_DIR.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)
        except OSError:
            return
        for p in dirs[KEEP_TRANSFERS:]:
            shutil.rmtree(p, ignore_errors=True)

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

    def log(self, text, level="info"):
        write_log(text)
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
                elif kind == "attention":
                    self._add("attention", "", "error")
                elif kind == "login_state":
                    self.login_ok, self.login_msg = msg[1], msg[3] or ""
                elif kind == "result":
                    self.results.append(msg[1])
                    self._add("result", "", "ok" if msg[1].get("ok") else "error", result=msg[1])
                elif kind == "job_done":
                    self.busy = False
                    if msg[1] == "batch":
                        res = msg[2] or []
                        good = sum(1 for r in res if r.ok)
                        self.summary = {"total": self.progress.get("max", len(res)), "done": len(res),
                                        "ok": good, "failed": len(res) - good, "dry": self.dry}
                    self._add("done", msg[1], "info", summary=self.summary if msg[1] == "batch" else None)
                    self.job = None

    # ---------------------------------------------------------------- Worker
    def _ensure_worker(self):
        if self.worker is None or not self.worker.is_alive():
            self.worker = ApiWorker(self.q, self.api_url)
            self.worker.start()

    def _begin(self, job):
        with self.lock:
            if self.busy:
                raise BridgeError("Es läuft bereits ein Vorgang – bitte warten oder „Stopp“.", 409)
            self.busy, self.job = True, job
        try:
            self._ensure_worker()
        except Exception:
            with self.lock:
                self.busy, self.job = False, None
            raise

    def login_public(self) -> dict:
        info = cred_info()
        return {"stored": info["stored"], "user": info["user"], "error": info["error"],
                "ok": self.login_ok, "message": self.login_msg}

    # ---------------------------------------------------------------- API-Funktionen
    def info(self):
        login = self.login_public()
        with self.lock:
            return {
                "app": "offer-bildtausch", "version": APP_VERSION, "mode": "api",
                "base_url": ADMIN_URL, "api_url": self.api_url, "host": urlparse(self.api_url).hostname,
                "busy": self.busy, "job": self.job, "dry": self.dry,
                "status": self.status, "progress": self.progress, "results": list(self.results),
                "summary": self.summary, "next": self.ev_base + len(self.events), "login": login,
                "fields": [{"key": f.key, "label": f.label, "file": f.file, "api": f.api, "follows": f.follows,
                            "only_if_present": f.only_if_present} for f in IMAGE_FIELDS],
                "exts": list(IMAGE_EXTS),
                "dirs": {"app": str(APP_DIR), "backup": str(BACKUP_DIR), "log": str(LOG_FILE),
                         "batch": str(self.batch_dir) if self.batch_dir else ""},
                "pid": os.getpid(), "uptime": int(time.time() - self.started),
            }

    def events_since(self, since):
        login = self.login_public()
        with self.lock:
            start = max(0, since - self.ev_base)
            return {"events": self.events[start:], "next": self.ev_base + len(self.events), "busy": self.busy,
                    "job": self.job, "status": self.status, "progress": self.progress, "summary": self.summary,
                    "login": login, "lost": since < self.ev_base}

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
        if not cred_info()["stored"]:
            raise BridgeError("Bitte zuerst oben im Fenster E-Mail und Passwort für das Backend eingeben.", 409)
        dry = bool(data.get("dry_run"))
        self._begin("run")
        with self.lock:
            self.dry, self.results, self.summary, self.batch_dir = dry, [], None, folder
            self.progress = {"value": 0, "max": sum(len(g["ids"]) for g in groups)}
            self.status = {"text": "Auftrag gestartet …", "level": "info"}
            meta = data.get("meta") or {}
            self._add("start", "Auftrag aus dem Banner-Set-Generator"
                      + (f" – Projekt „{meta.get('project')}“" if meta.get("project") else ""), "head")
        self.worker.submit("batch", groups=groups, dry_run=dry)
        return {"ok": True, "offers": sum(len(g["ids"]) for g in groups), "groups": len(groups)}

    def login(self, data):
        """Mit E-Mail und Passwort: anmelden und (bei Erfolg) verschlüsselt speichern.
        Ohne: mit den gespeicherten Zugangsdaten anmelden und ggf. das erste Offer lesen."""
        user, pw = str(data.get("username") or "").strip(), str(data.get("password") or "")
        first = parse_ids(str(data.get("first_id") or ""))
        if (user or pw) and not (user and pw):
            raise BridgeError("Bitte E-Mail und Passwort eingeben.")
        if not user and not cred_info()["stored"]:
            raise BridgeError("Es sind keine Zugangsdaten hinterlegt – bitte E-Mail und Passwort eingeben.", 409)
        self._begin("login")
        with self.lock:
            self.status = {"text": "Anmeldung wird geprüft …", "level": "info"}
        self.worker.submit("login", username=user or None, password=pw or None, first_id=first[0] if first else None)
        return {"ok": True}

    def logout(self):
        with self.lock:
            if self.busy:
                raise BridgeError("Es läuft gerade ein Vorgang – bitte warten.", 409)
        cred_delete()
        with self.lock:
            self.login_ok, self.login_msg = None, ""
        if self.worker and self.worker.is_alive():
            self.worker.api.forget()
        self.log("Gespeicherte Zugangsdaten gelöscht.", "warn")
        return {"ok": True}

    def stop(self):
        if self.worker and self.busy:
            self.worker.stop_event.set()
            self.log("Stopp angefordert – ein laufendes Offer wird noch sauber abgeschlossen.", "warn")
        return {"ok": True}

    def open_dir(self, data):
        which = data.get("which") or "app"
        path = {"app": APP_DIR, "backup": BACKUP_DIR, "batch": self.batch_dir or TRANSFER_DIR}.get(which, APP_DIR)
        open_folder(Path(path))
        return {"ok": True, "path": str(path)}

    def shutdown(self):
        def later():
            time.sleep(0.3)
            if self.worker and self.worker.is_alive():
                self.worker.shutdown()
                self.worker.join(timeout=15)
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
                          "/api/logout": b.logout, "/api/stop": b.stop,
                          "/api/open": lambda: b.open_dir(data), "/api/shutdown": b.shutdown}
                if u.path in routes:
                    return self._json(200, routes[u.path]())
            return self._json(404, {"error": "Unbekannte Adresse"})
        except BridgeError as e:
            return self._json(e.code, {"error": str(e)})
        except CredError as e:
            return self._json(409, {"error": str(e)})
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


def bridge_running(port=SERVER_PORT) -> dict | None:
    """Status eines schon laufenden Dienstes – oder None."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/status", timeout=2) as r:
            info = json.loads(r.read().decode("utf-8"))
            return info if info.get("app") == "offer-bildtausch" else None
    except Exception:
        return None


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
    running = bridge_running(args.port)
    if running:
        if running.get("mode") == "api":
            print(f"Der Bildtausch-Dienst läuft bereits (http://127.0.0.1:{args.port}).")
            return
        # alte Version (mit Chrome) läuft noch: beenden und durch diese ersetzen
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            req = urllib.request.Request(f"http://127.0.0.1:{args.port}/api/shutdown", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
            opener.open(req, timeout=3).close()
        except Exception:
            pass
        for _ in range(40):
            time.sleep(0.5)
            if not bridge_running(args.port):
                break
    try:
        register_protocol(Path(__file__).resolve())
    except Exception:
        pass
    bridge = Bridge(args.api_url, port=args.port)
    try:
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), BridgeHandler)
    except OSError as e:
        notify("Bildtausch-Dienst", f"Der Dienst konnte nicht starten – Port {args.port} ist belegt ({e}).")
        return
    httpd.daemon_threads = True
    BridgeHandler.bridge = bridge
    bridge.httpd = httpd
    bridge.log(f"Bildtausch-Dienst {APP_VERSION} gestartet (Port {args.port}, API {bridge.api_url}).")
    print(f"Bildtausch-Dienst läuft auf http://127.0.0.1:{args.port} – Steuerung im Banner-Set-Generator "
          f"(„Ins Backend“). Beenden mit Strg+C oder im Browser über „Dienst beenden“.")
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if bridge.worker and bridge.worker.is_alive():
            bridge.worker.shutdown()
            bridge.worker.join(timeout=15)
        bridge.log("Bildtausch-Dienst beendet.")


# =============================================================================
# Start
# =============================================================================
def console_credentials(api_url) -> int:
    import getpass
    print("=== Zugang zum Backend einrichten ===")
    print("E-Mail und Passwort wie bei admin.vorteile.net. " + CRED_HINT + "\n")
    try:
        info = cred_info()
        if info["stored"]:
            print(f"Hinterlegt ist bereits: {info['user']} (wird ersetzt)\n")
        user = input("E-Mail: ").strip()
        pw = getpass.getpass("Passwort (bleibt unsichtbar): ")
        if not user or not pw:
            print("Abgebrochen – nichts gespeichert.")
            return 1
        print("Prüfe die Anmeldung …")
        b = Backend(api_url)
        b.login(user, pw)
        cred_store(user, pw)
        print(f"Anmeldung als {user} hat funktioniert – Zugangsdaten gespeichert.")
        return 0
    except (CredError, LoginError, ApiError) as e:
        print(f"FEHLER: {e}\nNichts gespeichert.")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nAbgebrochen.")
        return 1


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Offer-Bildtausch für admin.vorteile.net (über die API)")
    ap.add_argument("--api-url", default=API_URL, help=argparse.SUPPRESS)
    ap.add_argument("--server", action="store_true",
                    help="ohne Fenster als Dienst starten – Steuerung im Banner-Set-Generator („Ins Backend“)")
    ap.add_argument("--port", type=int, default=SERVER_PORT, help=argparse.SUPPRESS)
    ap.add_argument("--zugang", action="store_true", help="Zugangsdaten in der Konsole hinterlegen bzw. ändern")
    ap.add_argument("--zugang-loeschen", action="store_true", help="gespeicherte Zugangsdaten löschen")
    ap.add_argument("--unregister", action="store_true", help="den Link „bsg-bildtausch:“ wieder abmelden (Windows)")
    args = ap.parse_args()

    if args.unregister:
        unregister_protocol()
        print("Link „bsg-bildtausch:“ abgemeldet.")
        return
    if args.zugang_loeschen:
        print("Zugangsdaten gelöscht." if cred_delete() else "Es waren keine Zugangsdaten gespeichert.")
        return
    if args.zugang:
        sys.exit(console_credentials(args.api_url))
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
    App(root, args.api_url)
    root.mainloop()


if __name__ == "__main__":
    main()
