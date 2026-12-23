#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
# ============================================================================
#  HUONG DAN (chi 1 file nay + 1 file playlist.txt ban tu tao)
# ============================================================================
#
#  1) Dan token bot Telegram vao BOT_TOKEN duoi day (lay o @BotFather -> /newbot)
#  2) Tao file "playlist.txt" canh file nay, moi dong dan 1 link danh sach phat
#  3) Chay:  python bot.py
#       - Lan dau chua biet chat_id: chay  python bot.py --tim-chat-id
#         roi dan so no in ra vao CHAT_ID duoi day (hoac goi /start cho bot)
#       - VUA CHAY: bot quet NGAY 1 luot tat ca link va bao cac danh sach phat
#         dang co video bi xoa, kem TOM TAT nhung gi da thay doi ke tu lan chay truoc
#       - Sau do cu 5 phut quet lai 1 lan: co thay doi moi bao, khong thi im lang
#
#  TIN NHAN GUI VE TELEGRAM (chi so luong; rieng video MOI thi co tieu de):
#     📁 Nhac Viet: 3/80 video bị xoá
#     📁 Kpop: có 2 video được thêm — 0/111 video bị xoá
#         • Tên video 1
#         • Tên video 2
#  => Khi co video duoc THEM hoac bi THAY THE, bot liet ke tieu de tung video,
#     moi video 1 dong. Muon tat: dat TITLE_LIST_MIN = 999. Muon chi bao khi nhieu:
#     dat TITLE_LIST_MIN = 5 (bao khi tu 5 video tro len).
#
#  Logic quet (theo tool quet.py cua ban): goi thang API trong cua YouTube,
#  lay con so YouTube tu ghi "N unavailable videos are hidden" + tong so video,
#  doi chieu voi so video that su con trong danh sach => so video bi xoa.
#  => KHONG can cai them thu vien nao (chi can Python).
#
#  MAY TINH TAT QUA DEM: bot nho trang thai trong state.json. Sang mo may chay lai,
#  bot quet lai 1 luot va tom tat nhung thay doi trong luc may tat (khong mat tin).
#  Muon tu dong chay: Task Scheduler > Create Task:
#        Trigger: Daily, repeat every 5 minutes, indefinitely
#        Action : python "duong_dan\\bot.py" --cron
#
#  --- NEU CMD BAO LOI SSL (CERTIFICATE_VERIFY_FAILED / self-signed certificate) ---
#  Do KHONG phai loi token, ma la chung chi HTTPS bi thay doi giua duong:
#  thuong do phan mem diet virus co tinh nang "quet HTTPS" (Kaspersky, ESET, Avast,
#  Bitdefender...), VPN hoac proxy. Bot tu dong thu cac kho chung chi khac nhau;
#  neu van khong duoc thi mo bot.py, doi dong duoi day thanh True roi chay lai:
#        ALLOW_INSECURE_SSL = True
#  (bo qua buoc kiem tra chung chi - bot van quet va gui tin nhan binh thuong).
#  Kiem tra nhanh dang bi chan o dau:  python bot.py --check-ssl
#
#  Cac che do:
#     python bot.py            chay lien tuc (mo cua so)
#     python bot.py --cron     chay 1 luot roi thoat (dung cho Task Scheduler)
#     python bot.py --full     quet lai tat ca ngay bay gio
#     python bot.py --once     kiem tra 1 lan, in ra man hinh (khong gui Telegram)
#     python bot.py --tim-chat-id   tim chat_id cua ban
#
#  === CHAY TREN RENDER.COM ===
#  Dat cac Environment Variables sau tren Render (khong can sua file):
#     BOT_TOKEN           = token tu @BotFather
#     CHAT_ID             = chat id Telegram (co the bo trong, bot se tu nhan khi /start)
#     PLAYLIST_URLS       = danh sach link, moi dong 1 link (co the "link | Ten")
#     DATA_DIR            = /data  (neu mount Persistent Disk, de giu state.json)
#     SELF_PING_SECONDS   = 600   (0 = tat self-ping)
#  Render se tu set PORT va RENDER_EXTERNAL_URL. Bot mo health server o PORT
#  de Render khong kill, va self-ping chinh no de khong bi sleep.
#
#  GHI CHU: Tool chay 24/7 nen KHONG ghi file log (chi in ra console cua Render).
#           Muon xem log thi vao Dashboard -> Logs cua Render.
# ============================================================================
"""
# ============================================================================
#  IMPORTS  (dua len truoc de config doc duoc ENV)
# ============================================================================
import argparse
import base64
import datetime as dt
import ssl
import tempfile
import gzip
import http.server
import json
import os
import queue
import random
import re
import signal
import socket
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ============================================================================
#  CAU HINH — doc tu ENV (Render) hoac hardcode
# ============================================================================
def _env(*names, default=""):
    for n in names:
        v = os.environ.get(n)
        if v is not None and v.strip() != "":
            return v.strip()
    return default


# >>> DÁN TOKEN BOT TELEGRAM VÀO ĐÂY (hoac dat ENV BOT_TOKEN) <<<
BOT_TOKEN = _env("BOT_TOKEN", "TELEGRAM_BOT_TOKEN", default="DÁN_TOKEN_VÀO_ĐÂY")
CHAT_ID   = _env("CHAT_ID", "TELEGRAM_CHAT_ID", default="")

# Danh sach phat nhap qua ENV (moi dong 1 link hoac "link | Ten"); dau phay cung duoc.
PLAYLIST_URLS_ENV = _env("PLAYLIST_URLS")

# Thu muc ghi state.json / playlist.txt (mount Persistent Disk tren Render)
DATA_DIR = _env("DATA_DIR")

# Self-ping giu Render khong sleep (giay). 0 = tat.
try:
    SELF_PING_SECONDS = int(_env("SELF_PING_SECONDS", default="600") or "600")
except ValueError:
    SELF_PING_SECONDS = 600

# >>> Tuy chinh (mac dinh da tot) <<<
CHECK_MINUTES = 5         # cu 5 phut quet 1 lan (co dinh)
REPLACE_TOLERANCE = 10    # lech tong so video <= 10 thi coi la "bi thay the"
CONFIRM_CHANGES = True    # doc lai xac nhan truoc khi bao (tranh bao nham)
TITLE_LIST_MIN = 1        # tu may video moi tro len thi liet ke tieu de (1 = luon liet ke)
TITLE_LIST_MAX = 50       # toi da bao nhieu video cho gon tin nhan
SESSION_GAP_MINUTES = 10  # lan chay truoc cach day >= 10 phut => coi la "mo tool lai"
# GitHub Actions chay moi gio (hay bi tre) -> dat ENV SESSION_GAP_MINUTES lon hon (vd 240)
# de khong gui lai bao cao day du moi lan chay.
try:
    SESSION_GAP_MINUTES = int(_env("SESSION_GAP_MINUTES", default=str(SESSION_GAP_MINUTES)))
except ValueError:
    pass
ALLOW_INSECURE_SSL = False  # True = bo qua kiem tra chung chi SSL (bat khi bi diet virus/VPN chan)
# ============================================================================

# ============================================================================
#  DUONG DAN — uu tien DATA_DIR neu co (Persistent Disk tren Render)
# ============================================================================
BASE_DIR = Path(__file__).resolve().parent
STATE_PATH        = BASE_DIR / "state.json"
PLAYLIST_TXT_PATH = BASE_DIR / "playlist.txt"

if DATA_DIR:
    try:
        _d = Path(DATA_DIR)
        _d.mkdir(parents=True, exist_ok=True)
        STATE_PATH        = _d / "state.json"
        PLAYLIST_TXT_PATH = _d / "playlist.txt"
    except Exception as _e:
        print(f"[WARN] Không dùng được DATA_DIR={DATA_DIR}: {_e}")

PLAYLIST_FILE_CANDIDATES = ["playlist.txt", "playlists.txt", "playlist"]

TG_LIMIT = 3900


# ===========================================================================
# 1. QUET YOUTUBE — theo logic cua tool quet.py
# ===========================================================================

YOUTUBE_BASE = "https://www.youtube.com"
API_PATH = "/youtubei/v1/"
FALLBACK_API_KEY = "AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"
FALLBACK_CLIENT_VERSION = "2.20240401.00.00"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

MAX_PAGES = 40          # toi da so trang khi liet ke video cua 1 danh sach phat

# Tool luon hoi YouTube bang tieng Anh de thong bao co dang chuan
_HIDDEN_PATTERNS = [
    r"(\d[\d.,]*)\s+unavailable videos?\s+(?:are|is)\s+hidden",
    r"(\d[\d.,]*)\s+videos?\s+(?:are|is)\s+hidden",
    r"(?:đã ẩn|an|hidden)\D{0,12}(\d[\d.,]*)\s+videos?\s+không xem được",
    r"đã ẩn\s+(\d[\d.,]*)",
    r"(\d[\d.,]*)\s+videos?\s+no disponibles",
    r"(\d[\d.,]*)\s+vid[eé]os?\s+indisponibles",
    r"(\d[\d.,]*)\s+v[íi]deos?\s+indispon[íi]veis",
    r"(\d[\d.,]*)\s+video\s+non disponibili",
    r"(\d[\d.,]*)\s+nicht verf[üu]gbare",
]
_HIDDEN_KEYWORDS = [
    "hidden", "unavailable", "không xem được", "không khả dụng",
    "no disponible", "oculto", "indisponible", "indisponível",
    "non disponibile", "nicht verfügbar", "недоступн", "недоступных",
    "无法", "無法", "已隐藏", "非表示", "verborgen", "ukryte", "niedostępne",
]
_UNAVAILABLE_TITLES = {
    "deleted video", "[deleted video]", "private video", "[private video]",
    "video không khả dụng", "video không công khai", "video riêng tư",
    "unavailable video", "[unavailable video]",
}


class ScanError(Exception):
    """Loi khi doc du lieu tu YouTube."""


class RateLimitedError(ScanError):
    """YouTube chan / gioi han truy cap."""


def iter_dicts(obj):
    """Duyet moi dict long ben trong (theo thu tu xuat hien)."""
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def _text(node):
    if not isinstance(node, dict):
        return ""
    if isinstance(node.get("simpleText"), str):
        return node["simpleText"]
    runs = node.get("runs")
    if isinstance(runs, list):
        return "".join(r.get("text", "") for r in runs if isinstance(r, dict))
    # Layout moi cua YouTube (lockupViewModel...) dung field "content" thay vi
    # simpleText/runs de chua chu -> neu khong doc them cai nay thi tieu de
    # video/danh sach phat cua may playlist dung layout moi se bi rong.
    if isinstance(node.get("content"), str):
        return node["content"]
    return ""


def _all_strings(obj):
    out = []
    for d in iter_dicts(obj):
        for v in d.values():
            if isinstance(v, str):
                out.append(v)
    return out


def _to_int(s):
    if s is None:
        return 0
    try:
        return int(re.sub(r"[^\d]", "", str(s)) or 0)
    except ValueError:
        return 0


def _fmt_int(n):
    try:
        return f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(n)


def _parse_hidden_from_text(txt):
    if not txt:
        return None
    for pat in _HIDDEN_PATTERNS:
        m = re.search(pat, txt, re.IGNORECASE)
        if m:
            return _to_int(m.group(1))
    low = txt.lower()
    if any(k in low for k in _HIDDEN_KEYWORDS):
        m = re.search(r"(\d[\d.,]*)", low)
        if m:
            return _to_int(m.group(1))
    return None


def _looks_like_hidden_banner(txt):
    low = (txt or "").lower()
    return any(k in low for k in _HIDDEN_KEYWORDS)


def extract_hidden_info(data, raw_text=""):
    """Doc thong bao cua YouTube ve video khong xem duoc.

    Tra ve dict:
        numbered : True neu YouTube co ghi SO CU THE ("N unavailable videos are hidden")
        banner   : True neu co thong bao (ke ca dang khong ghi so)
        count    : so YouTube ghi (0 neu khong ghi so)
        raw      : cau goc
    """
    candidates = []
    for d in iter_dicts(data):
        alerts = d.get("alerts")
        if not isinstance(alerts, list):
            continue
        for a in alerts:
            candidates.extend(_all_strings(a))
    if raw_text:
        candidates.append(raw_text[:200000])
    for txt in candidates:
        if not txt:
            continue
        if re.search(r"\d", txt):
            n = _parse_hidden_from_text(txt)
            if n is not None:
                return {"numbered": True, "banner": True, "count": n, "raw": txt[:200]}
        if _looks_like_hidden_banner(txt):
            return {"numbered": False, "banner": True, "count": 0, "raw": txt[:200]}
    return {"numbered": False, "banner": False, "count": 0, "raw": ""}


def extract_hidden_count(data, raw_text=""):
    """Tuong thich ham cu: tra ve (so YouTube ghi, cau goc)."""
    hi = extract_hidden_info(data, raw_text)
    return hi["count"], hi["raw"]


def extract_total_videos(data):
    """Tong so video cua danh sach phat (con so YouTube ghi o dau trang)."""
    for d in iter_dicts(data):
        node = d.get("pageHeaderViewModel")
        if isinstance(node, dict):
            for s in _all_strings(node):
                m = re.match(r"^\s*([\d.,]+)\s+videos?\s*$", s)
                if m:
                    return _to_int(m.group(1))
    for d in iter_dicts(data):
        node = d.get("playlistHeaderRenderer")
        if isinstance(node, dict):
            best = 0
            for s in _all_strings(node):
                m = re.match(r"^\s*([\d.,]+)\s+videos?\s*$", s)
                if m:
                    best = max(best, _to_int(m.group(1)))
            if best:
                return best
    return 0


def extract_playlist_title(data):
    for d in iter_dicts(data):
        pm = d.get("playlistMetadataRenderer")
        if isinstance(pm, dict) and isinstance(pm.get("title"), str):
            return pm["title"]
    for d in iter_dicts(data):
        lm = d.get("lockupMetadataViewModel")
        if isinstance(lm, dict):
            t = _text(lm.get("title") or {})
            if t:
                return t
    return ""


def extract_playlist_owner(data):
    """Ten chu kenh cua danh sach phat ('by SAMMY and 1 other')."""
    for d in iter_dicts(data):
        hv = d.get("pageHeaderViewModel")
        if not isinstance(hv, dict):
            continue
        for s in _all_strings(hv):
            m = re.match(r"^\s*by\s+(.+)$", s.strip(), re.IGNORECASE)
            if m:
                name = re.sub(r"\s+and\s+\d+\s+others?$", "", m.group(1).strip(), flags=re.IGNORECASE)
                if name:
                    return name.strip()
    return ""


def items_of(data):
    """(so muc video hien, tap id, tieu de tung video) — dem ca muc trung nhau."""
    n, ids, titles = 0, set(), {}
    for d in iter_dicts(data):
        v = d.get("playlistVideoRenderer")
        if isinstance(v, dict) and v.get("videoId"):
            title = _text(v.get("title") or {}).strip()
            if not title or title.lower() in _UNAVAILABLE_TITLES:
                continue                      # o trong = video da bi xoa
            n += 1
            ids.add(v["videoId"])
            titles[v["videoId"]] = title
            continue
        l = d.get("lockupViewModel")
        if isinstance(l, dict) and l.get("contentId") and str(l.get("contentType", "")).endswith("VIDEO"):
            n += 1
            ids.add(l["contentId"])
            t = _text((l.get("metadata") or {}).get("lockupMetadataViewModel", {}).get("title") or {})
            if not t:
                t = str(l.get("title") or "")
            if t.strip():
                titles[l["contentId"]] = t.strip()
    return n, ids, titles


def cont_tokens(data):
    """Cac token phan trang trong 1 phan hoi."""
    out = []
    for d in iter_dicts(data):
        cc = d.get("continuationCommand")
        if isinstance(cc, dict) and cc.get("token"):
            out.append(cc["token"])
            continue
        ci = d.get("continuationItemRenderer")
        if isinstance(ci, dict):
            t = (((ci.get("continuationEndpoint") or {}).get("continuationCommand") or {}).get("token"))
            if t:
                out.append(t)
    return out


class YouTubeClient:
    """Client toi thieu toi API trong cua YouTube (khong can thu vien ngoai)."""

    def __init__(self, hl="en", gl="US", timeout=30, retries=3):
        self.hl = hl
        self.gl = gl
        self.timeout = timeout
        self.retries = retries
        self._key = None
        self._client_version = FALLBACK_CLIENT_VERSION
        self._local = threading.local()
        self._lock = threading.Lock()

    # -- mang ---------------------------------------------------------------
    def _opener(self):
        op = getattr(self._local, "opener", None)
        if op is None:
            ctx = SSL_STATE.current()
            handlers = [urllib.request.ProxyHandler()]
            if ctx is not None:
                handlers.append(urllib.request.HTTPSHandler(context=ctx))
            op = urllib.request.build_opener(*handlers)
            op.addheaders = []
            self._local.opener = op
        return op

    def _rebuild_opener(self):
        self._local.opener = None
        return self._opener()

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Accept-Language": "%s,en;q=0.8" % self.hl,
            "Accept-Encoding": "gzip",
            "Origin": YOUTUBE_BASE,
            "X-Youtube-Client-Name": "1",
            "X-Youtube-Client-Version": self._client_version,
        }

    def api_key(self):
        with self._lock:
            if self._key:
                return self._key
        key = FALLBACK_API_KEY
        try:
            req = urllib.request.Request(YOUTUBE_BASE + "/", headers={
                "User-Agent": USER_AGENT,
                "Accept-Language": "%s,en;q=0.8" % self.hl,
                "Accept-Encoding": "gzip",
            })
            with self._opener().open(req, timeout=self.timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            txt = raw.decode("utf-8", "ignore")
            m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', txt)
            if m:
                key = m.group(1)
            m2 = re.search(r'"INNERTUBE_CONTEXT_CLIENT_VERSION":"([^"]+)"', txt)
            if m2:
                self._client_version = m2.group(1)
        except Exception:
            pass
        with self._lock:
            self._key = key
        return key

    def _post(self, endpoint, payload, _retry=0):
        key = self.api_key()
        body = dict(payload)
        body["context"] = {
            "client": {"clientName": "WEB", "clientVersion": self._client_version,
                       "hl": self.hl, "gl": self.gl},
            "user": {"lockedSafetyMode": False},
        }
        url = "%s%s%s?key=%s&prettyPrint=false" % (YOUTUBE_BASE, API_PATH, endpoint, key)
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=self._headers(), method="POST")
        try:
            with self._opener().open(req, timeout=self.timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
        except urllib.error.HTTPError as e:
            code = e.code
            if code == 429:
                if _retry < self.retries:
                    time.sleep(min(5 * (2 ** _retry), 30) + random.random())
                    return self._post(endpoint, payload, _retry + 1)
                raise RateLimitedError("YouTube đang giới hạn tốc độ (mã 429).")
            if code in (500, 502, 503) and _retry < self.retries:
                time.sleep(min(2 ** _retry + random.random(), 8))
                return self._post(endpoint, payload, _retry + 1)
            if code in (400, 401, 403) and _retry < self.retries:
                with self._lock:
                    self._key = None          # khoa API co the da cu
                time.sleep(1.0)
                return self._post(endpoint, payload, _retry + 1)
            raise ScanError("YouTube trả về lỗi %s" % code)
        except urllib.error.URLError as e:
            if is_ssl_cert_error(str(e)) or isinstance(getattr(e, "reason", None),
                                                       ssl.SSLCertVerificationError):
                if SSL_STATE.advance():          # diet virus/VPN chan HTTPS
                    self._rebuild_opener()
                    SSL_STATE.note_switch(GLOBAL_LOG)
                    return self._post(endpoint, payload, _retry)
                raise ScanError("Chứng chỉ HTTPS tới YouTube bị thay đổi giữa đường "
                                "(thường do phần mềm diệt virus/VPN). Xem hướng dẫn trong bot.py "
                                "hoặc chạy: python bot.py --check-ssl")
            if _retry < self.retries:
                time.sleep(min(2 ** _retry + random.random(), 8))
                return self._post(endpoint, payload, _retry + 1)
            raise ScanError("Không kết nối được tới YouTube (%s)" % (e.reason,))
        except Exception as e:
            msg = str(e)
            if isinstance(e, (socket.timeout, TimeoutError)) or "timed out" in msg.lower():
                if _retry < self.retries:
                    return self._post(endpoint, payload, _retry + 1)
                raise ScanError("Kết nối tới YouTube quá thời gian chờ")
            raise
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            if _retry < self.retries:
                time.sleep(min(4 * (2 ** _retry), 25) + random.random())
                return self._post(endpoint, payload, _retry + 1)
            raise RateLimitedError("YouTube trả về trang lạ (dấu hiệu bị tạm chặn).")

    # -- doc 1 danh sach phat ----------------------------------------------
    def playlist_info(self, pid):
        data = self._post("browse", {"browseId": "VL" + pid})
        raw_json = json.dumps(data, ensure_ascii=False)
        hi = extract_hidden_info(data, raw_json)
        listed, ids, titles = items_of(data)
        seen = set()
        for tok in cont_tokens(data):
            if tok in seen:
                continue
            seen.add(tok)
            if len(seen) > MAX_PAGES:
                break
            try:
                d2 = self._post("browse", {"continuation": tok})
            except ScanError:
                break
            n2, ids2, titles2 = items_of(d2)
            listed += n2
            ids |= ids2
            titles.update(titles2)
            for t2 in cont_tokens(d2):
                if t2 not in seen:
                    seen.add(t2)
        total = extract_total_videos(data) or listed
        # So video bi xoa:
        #   - YouTube co ghi so  -> dung dung con so do
        #   - co thong bao nhung KHONG ghi so -> uoc tinh = tong - so muc con hien
        #   - khong co thong bao -> 0 (muc thieu la do phia client, KHONG phai bi xoa)
        missing = max(0, total - listed)
        if hi["numbered"]:
            bad = hi["count"]
        elif hi["banner"]:
            bad = missing
        else:
            bad = 0
        return {
            "pid": pid,
            "name": extract_playlist_title(data) or pid,
            "owner": extract_playlist_owner(data),
            "total": total,
            "hidden": hi["count"],
            "hidden_numbered": hi["numbered"],
            "hidden_banner": hi["banner"],
            "hidden_raw": hi["raw"],
            "listed": listed,
            "bad": bad,
            "bad_estimated": bool(hi["banner"] and not hi["numbered"]),
            "ids": sorted(ids),
            "titles": titles,
            "url": "https://www.youtube.com/playlist?list=%s" % pid,
        }


_CLIENT = None
_CLIENT_LOCK = threading.Lock()


def get_client(cfg=None) -> YouTubeClient:
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = YouTubeClient(timeout=int((cfg or {}).get("timeout_seconds", 30) or 30))
    return _CLIENT


def normalize_playlist_input(raw: str) -> str:
    """Nhan link hoac ID danh sach phat -> tra ve ID."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    if "list=" in raw:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query)
        if qs.get("list"):
            return qs["list"][0]
        return raw.split("list=", 1)[1].split("&")[0]
    return raw


def fetch_playlist(url_or_id: str, cfg: dict = None, log=None) -> dict:
    """Doc 1 danh sach phat: tong so video, so video bi xoa, tap id video con lai."""
    pid = normalize_playlist_input(url_or_id)
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", pid or ""):
        raise ScanError("Link/ID danh sách phát không hợp lệ: %s" % (url_or_id,))
    info = get_client(cfg).playlist_info(pid)
    info["fetched_at"] = now_str()
    return info


# ===========================================================================
# 2. SO SANH 2 LAN QUET
# ===========================================================================

def diff_snapshots(old: dict, new: dict) -> dict:
    """So sanh 2 lan quet -> cac thay doi (chi so luong)."""
    ch = {"bad_before": 0, "bad_after": int(new.get("bad") or 0),
          "total_before": 0, "total_after": int(new.get("total") or 0),
          "delta_bad": 0, "delta_total": 0,
          "added": 0, "removed": 0, "verdict": None}
    if not old:
        return ch
    ch["bad_before"] = int(old.get("bad") or 0)
    ch["total_before"] = int(old.get("total") or 0)
    ch["delta_bad"] = ch["bad_after"] - ch["bad_before"]
    ch["delta_total"] = ch["total_after"] - ch["total_before"]

    old_ids = set(old.get("ids") or [])
    new_ids = set(new.get("ids") or [])
    new_only = new_ids - old_ids
    gone = old_ids - new_ids

    # Video moi duoc them: id moi xuat hien. Khi so video bi xoa TANG thi id do chi la
    # video vua bi loi (khong phai bi go), nen phai tru ra.
    if ch["delta_bad"] > 0 and gone:
        gone = list(sorted(gone))[min(ch["delta_bad"], len(gone)):]
    ch["added"] = len(new_only)
    ch["removed"] = len(gone)
    # id cua cac video MOI (duoc them vao / thay vao cho video bi xoa), theo thu tu trong DS
    ch["new_ids"] = [i for i in (new.get("ids") or []) if i in new_only]

    # KET LUAN theo dung mo ta cua nguoi dung:
    # khong con video bi xoa + tong so video lech khong qua REPLACE_TOLERANCE => bi thay the
    if ch["bad_before"] > 0 and ch["bad_after"] == 0 and abs(ch["delta_total"]) <= REPLACE_TOLERANCE:
        ch["verdict"] = "replaced"
    elif ch["delta_bad"] > 0:
        ch["verdict"] = "more_bad"
    elif ch["delta_bad"] < 0:
        ch["verdict"] = "less_bad"
    return ch


def video_title_lines(ch: dict, snap: dict) -> list:
    """Tiêu đề các video MỚI (được thêm vào, hoặc thay vào chỗ video bị xoá) — mỗi video 1 dòng."""
    ids = list(ch.get("new_ids") or [])
    titles = snap.get("titles") or {}
    if len(ids) < TITLE_LIST_MIN or not titles:
        return []
    out = []
    for vid in ids[:TITLE_LIST_MAX]:
        t = str(titles.get(vid) or "").strip()
        out.append(t or "(không rõ tiêu đề — id %s)" % vid)
    if len(ids) > TITLE_LIST_MAX:
        out.append("… và %d video khác" % (len(ids) - TITLE_LIST_MAX))
    return out


def changes_empty(ch: dict) -> bool:
    return not (ch.get("verdict") or ch.get("added") or ch.get("removed")
                or ch.get("delta_total"))


def describe_changes(ch: dict) -> str:
    """Mo ta ngan gon (chi so luong) cho 1 danh sach phat."""
    parts = []
    v = ch.get("verdict")
    if v == "replaced":
        parts.append(f"{ch['bad_before']} video bị xoá đã bị thay thế")
    elif v == "more_bad":
        parts.append(f"có thêm {ch['delta_bad']} video bị xoá")
    elif v == "less_bad":
        parts.append(f"bớt {abs(ch['delta_bad'])} video bị xoá (còn {ch['bad_after']})")
    if ch.get("added") and v != "replaced":
        parts.append(f"có {ch['added']} video được thêm")
    elif ch.get("added") and ch["added"] != ch.get("bad_before"):
        parts.append(f"{ch['added']} video mới")   # chi noi khi so moi khac so bi xoa
    if ch.get("removed"):
        parts.append(f"gỡ {ch['removed']} video")
    if not parts and ch.get("delta_total"):
        parts.append(f"tổng số video {ch['total_before']} → {ch['total_after']}")
    return ", ".join(parts) or "có thay đổi"


# ===========================================================================
# 3. TIN NHAN TELEGRAM (chi so luong)
# ===========================================================================

def now_str() -> str:
    return dt.datetime.now().strftime("%d/%m/%Y %H:%M:%S")


def fmt_gap(seconds: float) -> str:
    seconds = int(seconds)
    h, m = seconds // 3600, (seconds % 3600) // 60
    if h and m:
        return f"{h} giờ {m} phút"
    if h:
        return f"{h} giờ"
    return f"{max(m, 1)} phút"


def _bad_line(name: str, bad: int, total: int, owner: str = "", estimated: bool = False,
              url: str = "") -> str:
    tail = f" · {owner}" if owner else ""
    est = " (ước tính)" if estimated else ""
    line = f"📁 {name}: {bad}/{total} video bị xoá{est}{tail}"
    if url:
        line += f"\n   🔗 {url}"
    return line


def build_report_message(snaps: list) -> list:
    """Bao cao khi vua quet: danh sach phat nao dang co video bi xoa."""
    bad_snaps = [s for s in snaps if int(s.get("bad") or 0) > 0]
    if not bad_snaps:
        return [f"✅ Không danh sách phát nào có video bị xoá ({len(snaps)} danh sách phát)."]
    lines = [f"🟥 VIDEO BỊ XOÁ ({now_str()}) · {len(bad_snaps)}/{len(snaps)} danh sách phát"]
    for s in sorted(bad_snaps, key=lambda x: -int(x.get("bad") or 0)):
        lines.append(_bad_line(s.get("name") or s.get("pid"), int(s["bad"]), int(s["total"]),
                               s.get("owner") or "", bool(s.get("bad_estimated")),
                               s.get("url") or ""))
    return ["\n".join(lines)]


def event_parts(ev) -> tuple:
    """Cho phep event la 4 phan (ten, mo ta, bad, total), 5 (+ tieu de) hoac 6 (+ link)."""
    name = ev[0] if len(ev) > 0 else "?"
    desc = ev[1] if len(ev) > 1 else ""
    bad = ev[2] if len(ev) > 2 else 0
    total = ev[3] if len(ev) > 3 else 0
    details = list(ev[4]) if len(ev) > 4 and ev[4] else []
    url = ev[5] if len(ev) > 5 and ev[5] else ""
    return name, desc, bad, total, details, url


def build_changes_message(events: list) -> list:
    """1 tin cho ca luot quet: moi danh sach phat 1 dong (+ link) + tieu de video moi (neu co)."""
    if not events:
        return []
    lines = [f"🔄 THAY ĐỔI ({now_str()})"]
    for ev in events:
        name, desc, bad, total, details, url = event_parts(ev)
        lines.append(f"📁 {name}: {desc} — {bad}/{total} video bị xoá")
        if url:
            lines.append(f"   🔗 {url}")
        for d in details:
            lines.append(f"   • {d}")
    return ["\n".join(lines)]


def build_summary_message(gap: float, checked: int, events: list) -> str:
    """Tom tat thay doi ke tu lan chay truoc (khi vua mo tool)."""
    lines = [f"🌅 THAY ĐỔI TỪ LẦN CHẠY TRƯỚC ({fmt_gap(gap)}) — đã quét {checked} danh sách phát"]
    if events:
        for ev in events:
            name, desc, bad, total, details, url = event_parts(ev)
            lines.append(f"📁 {name}: {desc} — {bad}/{total} video bị xoá")
            if url:
                lines.append(f"   🔗 {url}")
            for d in details:
                lines.append(f"   • {d}")
    else:
        lines.append("✅ Không có danh sách phát nào thay đổi.")
    return "\n".join(lines)


def chunk_message(text: str, limit: int = TG_LIMIT) -> list:
    if len(text) <= limit:
        return [text]
    chunks = []
    for line in text.split("\n"):
        while len(line) > limit:
            chunks.append(line[:limit])
            line = line[limit:]
        chunks.append(line)
    parts, cur = [], ""
    for line in chunks:
        if cur and len(cur) + len(line) + 1 > limit:
            parts.append(cur.rstrip("\n"))
            cur = ""
        cur += line + "\n"
    if cur.strip():
        parts.append(cur.rstrip("\n"))
    return [p for p in parts if p] or [text[:limit]]


# ===========================================================================
# 4. LOG (chi in ra console — tool chay 24/7 nen KHONG ghi file)
# ===========================================================================

class Log:
    """Logger chi in ra console (stdout). Khong ghi file vi tool chay 24/7."""

    def __init__(self, enabled=True, save_file=None):
        # save_file giu lai de tuong thich signature cu, nhung khong dung
        self.enabled = enabled
        self.lock = threading.Lock()

    def __call__(self, msg: str, level: str = "INFO"):
        if not self.enabled:
            return
        line = f"[{now_str()}] [{level}] {msg}"
        with self.lock:
            try:
                print(line, flush=True)
            except Exception:
                try:
                    print(line.encode("ascii", "replace").decode("ascii"), flush=True)
                except Exception:
                    pass


def resolve_playlist_path() -> Path:
    first = Path(PLAYLIST_TXT_PATH)
    if first.exists():
        return first
    for name in PLAYLIST_FILE_CANDIDATES[1:]:
        p = first.parent / name
        if p.exists():
            return p
    return first


def looks_like_playlist_ref(s: str) -> bool:
    s = (s or "").strip()
    if not s:
        return False
    low = s.lower()
    if "youtube.com" in low or "youtu.be" in low or low.startswith("http"):
        return True
    return bool(re.fullmatch(r"(PL|RD|UU|OL|LL|FL|VL)[\w-]{8,}", s))


def parse_playlist_line(raw: str, line_no: int = 0):
    line = (raw or "").strip()
    if not line or line.startswith(("#", "//", ";")):
        return None
    enabled = True
    if line.startswith("!"):
        enabled, line = False, line[1:].strip()
    if " #" in line:
        line = line.split(" #", 1)[0].strip()
    if not line:
        return None
    if "|" in line:
        a, b = [x.strip() for x in line.split("|", 1)]
        a_ref, b_ref = looks_like_playlist_ref(a), looks_like_playlist_ref(b)
        if a_ref and not b_ref:
            link, name = a, b
        elif b_ref and not a_ref:
            link, name = b, a
        else:
            link, name = a, b
    elif "\t" in line:
        link, name = [x.strip() for x in line.split("\t", 1)]
    else:
        link, name = line, ""
    pid = normalize_playlist_input(link)
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", pid or ""):
        return None
    return {"url": f"https://www.youtube.com/playlist?list={pid}", "name": name,
            "enabled": enabled, "line_no": line_no}


def parse_playlist_txt(text: str) -> list:
    out, seen = [], {}
    for i, raw in enumerate((text or "").splitlines(), 1):
        ent = parse_playlist_line(raw, i)
        if not ent:
            continue
        pid = normalize_playlist_input(ent["url"])
        if pid in seen:
            if ent["enabled"]:
                out[seen[pid]]["enabled"] = True
            continue
        seen[pid] = len(out)
        out.append(ent)
    return out


class PlaylistStore:
    """Nguon danh sach phat: 1 file playlist.txt + (tuy chon) ENV PLAYLIST_URLS."""

    HEADER = "# Danh sach phat can theo doi - moi dong 1 link\n" \
             "# Them ten: <link> | Ten danh sach   ·   Tam tat: dat dau ! o dau dong\n"

    def __init__(self, log: Log, path=None):
        self.log = log
        self.path = Path(path) if path else resolve_playlist_path()
        self.items = []
        self._mtime = None
        self.load(quiet=True)

    def _mtime_now(self):
        try:
            return self.path.stat().st_mtime if self.path.exists() else None
        except OSError:
            return None

    def _env_items(self) -> list:
        """Doc PLAYLIST_URLS tu ENV (moi dong 1 link, hoac cach nhau bang dau phay)."""
        raw = (PLAYLIST_URLS_ENV or "").strip()
        if not raw:
            return []
        raw = raw.replace(",", "\n")
        return parse_playlist_txt(raw)

    def load(self, quiet: bool = False) -> list:
        self._mtime = self._mtime_now()
        items = []
        if self._mtime is not None:
            try:
                items = parse_playlist_txt(
                    self.path.read_text(encoding="utf-8", errors="replace"))
            except Exception as e:
                self.log(f"Không đọc được {self.path.name}: {e}", "WARN")

        # Gop them playlist tu ENV (Render)
        try:
            env_items = self._env_items()
        except Exception as e:
            env_items = []
            self.log(f"PLAYLIST_URLS lỗi định dạng: {e}", "WARN")
        if env_items:
            have = {normalize_playlist_input(p["url"]) for p in items}
            for p in env_items:
                pid = normalize_playlist_input(p["url"])
                if pid and pid not in have:
                    items.append(p)
                    have.add(pid)

        self.items = items
        if not quiet:
            self.log(f"{self.path.name}: {len(self.items)} dòng "
                     f"({'có' if env_items else 'không'} ENV PLAYLIST_URLS)")
        return self.items

    def reload_if_changed(self):
        # ENV khong doi trong runtime, chi can theo doi file
        if self._mtime_now() == self._mtime:
            return None
        old_by = {normalize_playlist_input(p["url"]): p for p in self.items}
        self.load()
        new_by = {normalize_playlist_input(p["url"]): p for p in self.items}
        added = [p for k, p in new_by.items() if k not in old_by]
        removed = [p for k, p in old_by.items() if k not in new_by]
        toggled = [p for k, p in new_by.items()
                   if k in old_by and (p.get("enabled", True) != old_by[k].get("enabled", True))]
        if not (added or removed or toggled):
            return None
        return {"added": added, "removed": removed, "toggled": toggled}

    def _write_txt_lines(self, lines: list):
        tmp = self.path.with_suffix(".txt.tmp")
        tmp.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    def _txt_lines(self) -> list:
        if not self.path.exists():
            return [self.HEADER.rstrip("\n")]
        return self.path.read_text(encoding="utf-8", errors="replace").splitlines()

    def add(self, link: str, name: str = "") -> str:
        pid = normalize_playlist_input(link)
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", pid or ""):
            return ""
        if any(normalize_playlist_input(p["url"]) == pid for p in self.items):
            return pid
        url = f"https://www.youtube.com/playlist?list={pid}"
        lines = self._txt_lines()
        lines.append(f"{url} | {name}".rstrip(" |") if name else url)
        self._write_txt_lines(lines)
        self.load()
        return pid

    def remove_pid(self, pid: str) -> bool:
        pid = normalize_playlist_input(pid)
        if not self.path.exists():
            return False
        lines, kept = self._txt_lines(), []
        for i, raw in enumerate(lines, 1):
            ent = parse_playlist_line(raw, i)
            if ent and normalize_playlist_input(ent["url"]) == pid:
                continue
            kept.append(raw)
        if len(kept) == len(lines):
            return False
        self._write_txt_lines(kept)
        self.load()
        return True

    def set_enabled(self, pid: str, enabled: bool) -> bool:
        pid = normalize_playlist_input(pid)
        if not self.path.exists():
            return False
        lines, done = self._txt_lines(), False
        for i, raw in enumerate(lines):
            ent = parse_playlist_line(raw, i + 1)
            if not ent or normalize_playlist_input(ent["url"]) != pid:
                continue
            body = raw.strip()[1:].strip() if raw.strip().startswith("!") else raw.strip()
            lines[i] = body if enabled else "!" + body
            done = True
            break
        if not done:
            return False
        self._write_txt_lines(lines)
        self.load()
        return True

    def active(self) -> list:
        return [p for p in self.items if p.get("url") and p.get("enabled", True) is not False]


def load_state(log: Log) -> dict:
    if not STATE_PATH.exists():
        return {"version": 2, "playlists": {}}
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        raw.setdefault("playlists", {})
        return raw
    except Exception as e:
        log(f"state.json hỏng, bắt đầu lại ({e})", "WARN")
        return {"version": 2, "playlists": {}}


def save_state(state: dict, log: Log):
    try:
        tmp = STATE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, STATE_PATH)
    except Exception as e:
        log(f"Không ghi được state.json: {e}", "ERROR")


# ===========================================================================
# 5. TELEGRAM
# ===========================================================================

# Loi mang tam thoi (Windows hay gap): ket noi bi ngat giua chung, khong phai loi bot
_TRANSIENT_NET_PAT = re.compile(
    r"(winerror 1005[0-9]|winerror 1006[0-9]|forcibly closed|connection aborted|connection reset|"
    r"remote end closed|eof occurred|timed out|temporarily unavailable|network is unreachable|"
    r"no route to host|connection refused|ssl|bad gateway|502|503)", re.I)


def is_transient_net_error(text: str) -> bool:
    return bool(_TRANSIENT_NET_PAT.search(text or ""))


_SSL_ERR_PAT = re.compile(
    r"(CERTIFICATE_VERIFY_FAILED|certificate verify failed|self-signed certificate|"
    r"SSLCertVerificationError|certificate is not trusted|unable to get local issuer)", re.I)


def is_ssl_cert_error(text: str) -> bool:
    """Loi chung chi HTTPS bi thay doi giua duong (khong phai loi token)."""
    return bool(_SSL_ERR_PAT.search(text or ""))


def ssl_advice() -> str:
    return (
        "  => NGUYÊN NHÂN KHÔNG PHẢI TOKEN. Token đúng vẫn bị lỗi này vì chứng chỉ HTTPS\n"
        "     bị thay đổi giữa đường. Thường do:\n"
        "       - phần mềm diệt virus có tính năng quét HTTPS/SSL (Kaspersky, ESET, Avast,\n"
        "         Bitdefender, AVG, Comodo...)\n"
        "       - VPN / proxy / phần mềm tăng tốc mạng đang chạy\n"
        "  => CÁCH XỬ LÝ (chọn 1):\n"
        "       1) Mở bot.py, đặt  ALLOW_INSECURE_SSL = True  rồi chạy lại (nhanh nhất).\n"
        "       2) Hoặc tắt tính năng \"quét HTTPS/SSL\" trong phần mềm diệt virus,\n"
        "          hoặc tắt VPN/proxy rồi chạy lại.\n"
        "       3) Kiểm tra xem bị chặn ở đâu:  python bot.py --check-ssl"
    )


class SslFallback:
    """Tự chuyển sang kho chứng chỉ khác khi HTTPS bị phần mềm diệt virus/VPN can thiệp.

    Lần lượt thử: mặc định -> truststore (kho của Windows) -> certifi -> đọc trực tiếp
    kho chứng chỉ Windows -> (nếu ALLOW_INSECURE_SSL) không kiểm tra chứng chỉ.
    """

    def __init__(self):
        self._ctxs = None
        self.index = 0
        self.announced = False

    @staticmethod
    def _pem(der: bytes) -> str:
        b64 = base64.b64encode(der).decode("ascii")
        body = "\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
        return "-----BEGIN CERTIFICATE-----\n%s\n-----END CERTIFICATE-----\n" % body

    def _windows_store(self):
        if os.name != "nt":
            return None
        blocks = []
        for store in ("ROOT", "CA"):
            try:
                for cert, enc, _trust in ssl.enum_certificates(store):
                    if enc == "x509_asn":
                        blocks.append(self._pem(cert))
            except Exception:
                pass
        if not blocks:
            return None
        tmp = Path(tempfile.gettempdir()) / "ytmon-windows-ca.pem"
        tmp.write_text("".join(blocks), encoding="ascii")
        return ssl.create_default_context(cafile=str(tmp))

    def contexts(self):
        if self._ctxs is not None:
            return self._ctxs
        out = []
        for label, maker in (("mặc định", lambda: ssl.create_default_context()),
                             ("kho chứng chỉ Windows", self._windows_store)):
            try:
                ctx = maker()
                if ctx is not None:
                    out.append((label, ctx))
            except Exception:
                pass
        try:                                     # truststore: dùng kho chứng chỉ của hệ điều hành
            import truststore                    # type: ignore
            out.append(("kho chứng chỉ Windows (truststore)",
                        truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)))
        except Exception:
            pass
        try:
            import certifi                       # type: ignore
            out.append(("certifi", ssl.create_default_context(cafile=certifi.where())))
        except Exception:
            pass
        if ALLOW_INSECURE_SSL:
            out.append(("không kiểm tra chứng chỉ", ssl._create_unverified_context()))
        self._ctxs = out or [("mặc định", None)]
        return self._ctxs

    @property
    def label(self) -> str:
        return self.contexts()[self.index][0]

    def current(self):
        return self.contexts()[self.index][1]

    def advance(self) -> bool:
        if self.index + 1 >= len(self.contexts()):
            return False
        self.index += 1
        return True

    def reset(self):
        self.index = 0
        self.announced = False

    def note_switch(self, log=None):
        if self.announced:
            return
        self.announced = True
        if log is None:
            def log(msg, level="WARN"):       # chua co logger (vd. trong client YouTube)
                print(f"[{level}] {msg}", flush=True)
        if "không kiểm tra" in self.label:
            log("HTTPS bị chặn bởi phần mềm diệt virus/VPN. Đã chuyển sang chế độ bỏ qua "
                "kiểm tra chứng chỉ (ALLOW_INSECURE_SSL=True) — bot vẫn chạy bình thường.", "WARN")
        else:
            log(f"Chứng chỉ HTTPS bị thay đổi giữa đường (thường do phần mềm diệt virus/VPN). "
                f"Đã tự chuyển sang: {self.label}.", "WARN")


SSL_STATE = SslFallback()
GLOBAL_LOG = None        # duoc gan khi bot chay that (de bao loi SSL ra man hinh/log)


def build_https_opener():
    """Opener có hỗ trợ SSL theo kho chứng chỉ đang dùng."""
    ctx = SSL_STATE.current()
    try:
        if ctx is None:
            return urllib.request.build_opener()
        return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
    except Exception:
        return urllib.request.build_opener()


def is_placeholder(tok: str) -> bool:
    tok = (tok or "").strip()
    return (not tok) or ("DÁN_TOKEN" in tok.upper()) or ("DAN_TOKEN" in tok.upper())


def parse_chat_id(raw):
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


def merge_chat_ids(cfg: dict, state: dict, log: Log) -> list:
    ids = []
    fixed = parse_chat_id(CHAT_ID)
    if fixed is not None:
        ids.append(fixed)
    for x in (state or {}).get("chat_ids") or []:
        try:
            xi = int(x)
        except (TypeError, ValueError):
            continue
        if xi not in ids:
            ids.append(xi)
    cfg["chat_ids"] = ids
    return ids


def save_chat_ids(cfg: dict, state: dict, log: Log):
    state["chat_ids"] = cfg.get("chat_ids") or []
    save_state(state, log)


class Telegram:
    def __init__(self, token: str, log: Log, dry_run: bool = False):
        self.token = (token or "").strip()
        self.log = log
        self.dry_run = dry_run
        self.offset = None
        self.outbox = queue.Queue()
        self._stop = threading.Event()
        self._handlers = []
        self.opener = build_https_opener()

    def _open(self, req, timeout):
        return self.opener.open(req, timeout=timeout)

    def call(self, method: str, timeout: int = 70, **params):
        if self.dry_run:
            return {"ok": True, "result": []}
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        data = json.dumps(params).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        while True:
            try:
                with self._open(req, timeout) as r:
                    return json.loads(r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                try:
                    body = json.loads(e.read().decode("utf-8", "replace"))
                except Exception:
                    body = {"ok": False, "description": f"HTTP {e.code}"}
                return body
            except Exception as e:
                msg = str(e)
                reason = getattr(e, "reason", None)
                # Loi chung chi HTTPS (diet virus/VPN chan giua duong) -> thu kho chung chi ke tiep
                if is_ssl_cert_error(msg) or isinstance(reason, ssl.SSLCertVerificationError):
                    if SSL_STATE.advance():
                        self.opener = build_https_opener()
                        SSL_STATE.note_switch(self.log)
                        continue
                    return {"ok": False, "ssl": True, "description": msg}
                if isinstance(e, (socket.timeout, TimeoutError)) or "timed out" in msg.lower():
                    return {"ok": False, "timeout": True, "description": f"timeout ({msg})"}
                if is_transient_net_error(msg):
                    return {"ok": False, "net": True, "description": msg}
                return {"ok": False, "description": msg}

    def get_me(self):
        return self.call("getMe", timeout=20)

    def send(self, chat_id, text: str, preview: bool = False):
        if self.dry_run:
            print(f"\n----- [DRY-RUN] tin nhắn gửi tới chat {chat_id} -----")
            print(text)
            print("----- hết tin nhắn -----")
            return
        for part in chunk_message(text):
            self.outbox.put((chat_id, part, preview))

    def send_many(self, chat_ids, texts):
        if isinstance(texts, str):
            texts = [texts]
        for cid in chat_ids or []:
            for t in texts:
                if isinstance(t, str) and t.strip():
                    self.send(cid, t)

    def _sender_loop(self):
        while not self._stop.is_set():
            try:
                chat_id, text, preview = self.outbox.get(timeout=1)
            except queue.Empty:
                continue
            for attempt in range(3):
                r = self.call("sendMessage", timeout=30, chat_id=chat_id, text=text,
                              disable_web_page_preview=not preview)
                if r.get("ok"):
                    break
                desc = str(r.get("description") or r)
                m = re.search(r"retry after (\d+)", desc, re.I)
                if m:
                    time.sleep(min(int(m.group(1)) + 1, 60))
                    continue
                if r.get("net") or is_transient_net_error(desc):
                    time.sleep(2 * (attempt + 1))       # mang chap chon: thu lai, khong on ao
                    continue
                self.log(f"Gửi Telegram lỗi (lần {attempt + 1}): {desc[:150]}", "WARN")
                time.sleep(2)
            self.outbox.task_done()

    def on_command(self, fn):
        self._handlers.append(fn)

    def _dispatch(self, update: dict):
        msg = update.get("message") or update.get("edited_message") or {}
        text = (msg.get("text") or "").strip()
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        if not text or chat_id is None:
            return
        for fn in self._handlers:
            try:
                fn(chat_id, text, chat)
            except Exception as e:
                self.log(f"Lỗi xử lý lệnh “{text[:40]}”: {e}", "ERROR")

    def poll_once(self, state: dict = None, wait: int = 0):
        offset = (state or {}).get("tg_offset")
        r = self.call("getUpdates", timeout=max(20, int(wait) + 20), offset=offset, timeout_s=int(wait))
        n = 0
        if r.get("ok") and isinstance(r.get("result"), list):
            for up in r["result"]:
                if not isinstance(up, dict):
                    continue
                if state is not None:
                    state["tg_offset"] = up.get("update_id", 0) + 1
                self._dispatch(up)
                n += 1
        return n

    def flush(self, seconds: float = 10.0) -> bool:
        end = time.time() + seconds
        while not self.outbox.empty() and time.time() < end:
            time.sleep(0.2)
        return self.outbox.empty()

    def _poll_loop(self):
        backoff = 3
        net_fails = 0
        while not self._stop.is_set():
            if self.dry_run:
                time.sleep(2)
                continue
            r = self.call("getUpdates", timeout=60, offset=self.offset, timeout_s=25)
            if not r.get("ok"):
                if r.get("timeout"):
                    time.sleep(1)
                    continue
                if r.get("net"):
                    # Mang chap chon / bi ngat ket noi: thu lai, chi nhac 1 lan cho khoi roi
                    net_fails += 1
                    if net_fails == 1:
                        self.log("Mạng tới Telegram bị ngắt tạm thời (connection reset). "
                                 "Bot tự thử lại — việc quét danh sách phát KHÔNG bị ảnh hưởng.", "WARN")
                    elif net_fails in (10, 60):
                        self.log(f"Vẫn chưa kết nối lại được Telegram ({net_fails} lần thử). "
                                 "Kiểm tra mạng/WiFi, VPN hoặc phần mềm diệt virus.", "WARN")
                    time.sleep(min(2 + net_fails, 20))   # thu lai nhanh khi mang chap chon
                    continue
                net_fails = 0
                desc = str(r.get("description") or r)
                if "Conflict" in desc:
                    self.log("Telegram báo 409 Conflict: bot đang chạy ở nơi khác.", "WARN")
                else:
                    self.log(f"getUpdates lỗi: {desc[:150]}", "WARN")
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)
                continue
            if net_fails:
                self.log(f"Đã kết nối lại Telegram (sau {net_fails} lần thử).")
                net_fails = 0
            backoff = 3
            for up in (r.get("result") if isinstance(r.get("result"), list) else []):
                if not isinstance(up, dict):
                    continue
                self.offset = up.get("update_id", 0) + 1
                self._dispatch(up)

    def start(self):
        self._stop.clear()
        threading.Thread(target=self._sender_loop, name="tg-sender", daemon=True).start()
        threading.Thread(target=self._poll_loop, name="tg-poller", daemon=True).start()

    def stop(self):
        self._stop.set()


def peer_cert_strings(host: str, port: int = 443, timeout: int = 12):
    """Chuoi chu trong chung chi ma may chu dang trinh ra — de biet AI dang ky (diet virus/VPN)."""
    ctx = ssl._create_unverified_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as ss:
                der = ss.getpeercert(binary_form=True) or b""
        out, cur = [], bytearray()
        for b in der:
            if 32 <= b < 127:
                cur.append(b)
            else:
                if len(cur) >= 5:
                    out.append(cur.decode("ascii", "replace"))
                cur = bytearray()
        if len(cur) >= 5:
            out.append(cur.decode("ascii", "replace"))
        return out[:14]
    except Exception as e:
        return ["(không đọc được: %s)" % str(e)[:80]]


def cmd_check_ssl(args) -> int:
    """Kiem tra ket noi HTTPS khi bi loi chung chi (diet virus/VPN chan)."""
    print("=" * 68)
    print(" KIỂM TRA KẾT NỐI HTTPS")
    print("=" * 68)
    print(f"  Python        : {sys.version.split()[0]} ({sys.executable})")
    print(f"  Hệ điều hành  : {'Windows' if os.name == 'nt' else os.name}")
    print(f"  ALLOW_INSECURE_SSL = {ALLOW_INSECURE_SSL}")
    for env in ("SSL_CERT_FILE", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(env)
        if val:
            print(f"  {env:14s}: {val}")
    print()
    print("  Kho chứng chỉ sẽ thử lần lượt:")
    ctxs = SSL_STATE.contexts()
    for i, (label, _ctx) in enumerate(ctxs):
        print(f"    {i + 1}. {label}")
    print()

    print("  Chứng chỉ máy chủ đang trình ra (đọc không kiểm tra):")
    for host in ("api.telegram.org", "www.youtube.com"):
        strs = peer_cert_strings(host)
        print(f"      {host}: {', '.join(strs) if strs else '(không đọc được)'}")
    print()

    tg_ok = yt_ok = None
    for i, (label, ctx) in enumerate(ctxs):
        def opener_for(ctx=ctx):
            if ctx is None:
                return urllib.request.build_opener()
            return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        tg_err = yt_err = ""
        try:
            req = urllib.request.Request("https://api.telegram.org/")
            with opener_for().open(req, timeout=15) as r:
                r.read(64)
            tg_err = "OK"
        except Exception as e:
            tg_err = str(getattr(e, "reason", e))[:110]
        try:
            req = urllib.request.Request(YOUTUBE_BASE, headers={"User-Agent": USER_AGENT})
            with opener_for().open(req, timeout=15) as r:
                r.read(64)
            yt_err = "OK"
        except Exception as e:
            yt_err = str(getattr(e, "reason", e))[:110]
        mark = " <== DÙNG ĐƯỢC" if (tg_err == "OK" and yt_err == "OK") else ""
        print(f"  [{i + 1}] {label}")
        print(f"      Telegram : {tg_err}")
        print(f"      YouTube  : {yt_err}{mark}")
        if tg_ok is None and tg_err == "OK":
            tg_ok = i + 1
        if yt_ok is None and yt_err == "OK":
            yt_ok = i + 1
    print()
    if tg_ok and yt_ok:
        print(f"  => Kết nối được bằng kho chứng chỉ số {max(tg_ok, yt_ok)} "
              f"({ctxs[max(tg_ok, yt_ok) - 1][0]}).")
        print("     Bot sẽ TỰ DÙNG kho này, bạn không cần làm gì thêm.")
        if max(tg_ok, yt_ok) >= 2:
            print("     (Chứng chỉ trên máy bạn đã bị phần mềm diệt virus/VPN thay đổi.)")
        return 0
    print("  => KHÔNG kết nối được bằng kho chứng chỉ nào đang bật.")
    print(ssl_advice())
    if not ALLOW_INSECURE_SSL:
        print("     Sau khi đặt ALLOW_INSECURE_SSL = True, chạy lại lệnh này để xem chắc chắn.")
    return 1


def find_chat_id(token: str, log: Log):
    tg = Telegram(token, log)
    me = tg.get_me()
    if not me.get("ok"):
        desc = str(me.get("description") or "")
        if me.get("ssl") or is_ssl_cert_error(desc):
            print("[LỖI] Không kết nối được Telegram: chứng chỉ HTTPS bị thay đổi giữa đường.")
            print(ssl_advice())
        else:
            print(f"[LỖI] Token không hợp lệ hoặc không kết nối được Telegram: {desc[:200]}")
        return None
    username = (me.get("result") or {}).get("username", "?")
    print()
    print("=" * 68)
    print(f" Bot của bạn: @{username}")
    print(" Mở Telegram → tìm bot này → bấm Start (hoặc gõ /start).")
    print(" Đang chờ… (Ctrl+C để thoát)")
    print("=" * 68)
    offset, end = None, time.time() + 600
    while time.time() < end:
        r = tg.call("getUpdates", timeout=45, offset=offset, timeout_s=25)
        if not r.get("ok"):
            time.sleep(3)
            continue
        for up in (r.get("result") if isinstance(r.get("result"), list) else []):
            if not isinstance(up, dict):
                continue
            offset = up.get("update_id", 0) + 1
            chat = ((up.get("message") or up.get("edited_message") or {}).get("chat")) or {}
            cid = chat.get("id")
            if cid is None:
                continue
            name = chat.get("first_name") or chat.get("username") or chat.get("title") or ""
            print()
            print(f"  ✅ CHAT_ID của bạn = {cid}   ({name})")
            print(f'  → Dán vào bot.py:  CHAT_ID = "{cid}"')
            print()
            tg.call("sendMessage", chat_id=cid,
                    text="✅ Đã kết nối bot theo dõi danh sách phát YouTube.")
            return cid
    print("Hết thời gian chờ. Chạy lại lệnh này và nhắn /start cho bot nhé.")
    return None


# ===========================================================================
# 6. TRINH GIAM SAT
# ===========================================================================

class Monitor:
    def __init__(self, cfg: dict, state: dict, tg: Telegram, log: Log, store: PlaylistStore = None):
        self.cfg = cfg
        self.state = state
        self.tg = tg
        self.log = log
        self.store = store or PlaylistStore(log)
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.paused = False
        self.force_check = threading.Event()
        self.force_full = False
        self.fail_counts = {}
        self.warned_fail = {}
        self.last_check_at = {}
        self.next_check_at = {}
        self.last_error = {}
        self.snap_cache = {}
        self.cooldown_until = 0.0
        self.blocked_notified = False
        self._last_check_start = 0.0

    # --- danh sach phat ----------------------------------------------------
    def playlists(self) -> list:
        try:
            change = self.store.reload_if_changed()
        except Exception as e:
            change = None
            self.log(f"Lỗi đọc lại playlist.txt: {e}", "WARN")
        if change:
            self._on_playlist_change(change)
        return self.store.active()

    def _on_playlist_change(self, change: dict):
        now = time.time()
        for p in change["added"]:
            self.next_check_at[self._pid(p)] = now
        for p in change["removed"]:
            self.next_check_at.pop(self._pid(p), None)
        for p in change["toggled"]:
            if p.get("enabled", True) is not False:
                self.next_check_at[self._pid(p)] = now
        lines = [f"📝 {self.store.path.name} VỪA ĐƯỢC SỬA"]
        if change["added"]:
            lines.append(f"➕ thêm {len(change['added'])} danh sách phát")
        if change["removed"]:
            lines.append(f"➖ bỏ {len(change['removed'])} danh sách phát")
        if change["toggled"]:
            lines.append(f"🔁 bật/tắt {len(change['toggled'])} danh sách phát")
        lines.append(f"Tổng đang theo dõi: {len(self.store.active())}")
        self.log(" | ".join(lines))
        if self.cfg.get("chat_ids"):
            self.tg.send_many(self.cfg["chat_ids"], ["\n".join(lines)])

    def _pid(self, pl: dict) -> str:
        return normalize_playlist_input(pl.get("url", ""))

    def interval(self, pid: str = "") -> float:
        return float(self.cfg.get("check_interval_minutes", CHECK_MINUTES) or CHECK_MINUTES) * 60

    # --- kiem tra 1 danh sach phat ----------------------------------------
    def check_one(self, pl: dict, first_run: bool = False) -> dict:
        pid = self._pid(pl)
        cfg = self.cfg
        try:
            snap = fetch_playlist(pl["url"], cfg, self.log)
        except RateLimitedError as e:
            self.fail_counts[pid] = self.fail_counts.get(pid, 0) + 1
            self.last_error[pid] = f"bị chặn/giới hạn: {e}"
            self._enter_cooldown(str(e))
            raise
        except Exception as e:
            self.fail_counts[pid] = self.fail_counts.get(pid, 0) + 1
            self.last_error[pid] = str(e)
            n = self.fail_counts[pid]
            self.log(f"Lỗi đọc danh sách phát {pid}: {e} (lần {n})", "WARN")
            if n >= 3 and not self.warned_fail.get(pid):
                self.warned_fail[pid] = True
                self.tg.send_many(cfg.get("chat_ids"),
                                  [f"⚠️ KHÔNG ĐỌC ĐƯỢC DANH SÁCH PHÁT\n📁 {pl.get('name') or pid}\n"
                                   f"Lỗi: {str(e)[:200]}\nBot sẽ thử lại ở lần quét sau."])
            raise
        self.fail_counts[pid] = 0
        self.warned_fail[pid] = False
        self.last_error.pop(pid, None)

        if pl.get("name"):
            snap["name"] = pl["name"]

        with self.lock:
            old = (self.state.get("playlists") or {}).get(pid)
            ch = diff_snapshots(old, snap)
            changed = bool(old) and not changes_empty(ch)

        # doc lai xac nhan truoc khi bao (tranh bao nham)
        if changed and not first_run and cfg.get("confirm_changes", CONFIRM_CHANGES):
            try:
                snap2 = fetch_playlist(pl["url"], cfg, self.log)
                if pl.get("name"):
                    snap2["name"] = pl["name"]
                ch2 = diff_snapshots(old, snap2)
                if changes_empty(ch2):
                    self.log(f"Bỏ qua thay đổi thoáng qua ở “{snap2.get('name')}” "
                             f"(quét lại lần 2 không xác nhận)")
                    snap, ch, changed = snap2, ch2, False
                else:
                    snap, ch = snap2, ch2
            except Exception as e:
                self.log(f"Không quét lại được để xác nhận ({str(e)[:80]}) — vẫn báo thay đổi.", "WARN")

        info = {"url": snap["url"], "name": snap["name"], "owner": snap.get("owner", ""),
                "bad_estimated": bool(snap.get("bad_estimated")),
                "total": int(snap.get("total") or 0), "bad": int(snap.get("bad") or 0),
                "hidden": int(snap.get("hidden") or 0), "listed": int(snap.get("listed") or 0),
                "ids": snap.get("ids") or [], "titles": snap.get("titles") or {},
                "fetched_at": snap.get("fetched_at") or now_str(),
                "last_check": time.time()}
        with self.lock:
            self.state.setdefault("playlists", {})[pid] = info
            self.snap_cache[pid] = snap
        save_state(self.state, self.log)

        self.last_check_at[pid] = time.time()
        return {"snap": snap, "changes": ch, "changed": changed, "first": not old}

    def _event_of(self, snap: dict, ch: dict):
        return (snap.get("name") or snap.get("pid") or "?",
                describe_changes(ch), int(snap.get("bad") or 0), int(snap.get("total") or 0),
                video_title_lines(ch, snap), snap.get("url") or "")

    def _send_changes(self, events: list):
        if not events:
            return
        for ev in events:
            name, desc, bad, total, details, url = event_parts(ev)
            self.log(f"THAY ĐỔI: {name} — {desc} ({bad}/{total} video bị xoá)"
                     + (f" | {len(details)} tiêu đề video mới" if details else ""))
        self.tg.send_many(self.cfg["chat_ids"], build_changes_message(events))

    # --- chong bi chan -----------------------------------------------------
    def in_cooldown(self) -> bool:
        return time.time() < self.cooldown_until

    def _enter_cooldown(self, reason: str):
        minutes = 15.0
        self.cooldown_until = time.time() + minutes * 60
        self.log(f"YouTube chặn/giới hạn → nghỉ {minutes:g} phút. Lý do: {reason[:160]}", "WARN")
        if not self.blocked_notified:
            self.blocked_notified = True
            self.tg.send_many(self.cfg.get("chat_ids"),
                              ["⏸ YOUTUBE ĐANG TẠM CHẶN / GIỚI HẠN\n"
                               f"Lý do: {reason[:200]}\n"
                               f"Bot tự nghỉ {minutes:g} phút rồi thử lại."])

    def _next_delay(self, pid: str) -> float:
        base = self.interval(pid)
        fails = self.fail_counts.get(pid, 0)
        if fails:
            base = min(max(base, 300) * (2 ** min(fails - 1, 4)), 3600)
        return min(base * random.uniform(0.9, 1.1), 3600.0)

    def _wait_min_gap(self):
        gap = 0.5
        wait = self._last_check_start + gap - time.time()
        if wait > 0:
            self.stop_event.wait(min(wait, gap))

    # --- 1 luot (che do --cron va luc vua mo tool) -------------------------
    def scan_all(self, force: bool = True) -> dict:
        """Quet 1 luot tat ca danh sach phat den han; tra ve thong ke + su kien."""
        stats = {"checked": 0, "changed": 0, "first": 0, "errors": 0, "skipped": 0}
        now = time.time()
        gap = None
        last = float(self.state.get("last_run") or 0)
        if last:
            gap = max(0.0, now - last)
        events, snaps = [], []
        cd = float(self.state.get("cooldown_until") or 0)
        if cd and now < cd:
            self.log(f"Đang trong thời gian nghỉ do YouTube chặn — còn {int(cd - now)} giây.")
            return {"stats": stats, "events": events, "snaps": snaps, "gap": gap,
                    "first_run": not last, "skipped_cooldown": True}

        for pl in self.playlists():
            if self.stop_event.is_set():
                break
            pid = self._pid(pl)
            if not force and time.time() < self.next_check_at.get(pid, 0):
                stats["skipped"] += 1
                continue
            self._wait_min_gap()
            self._last_check_start = time.time()
            try:
                r = self.check_one(pl)
            except RateLimitedError:
                self.state["cooldown_until"] = self.cooldown_until
                save_state(self.state, self.log)
                stats["errors"] += 1
                break
            except Exception:
                stats["errors"] += 1
                self.next_check_at[pid] = time.time() + self._next_delay(pid)
                continue
            stats["checked"] += 1
            snaps.append(r["snap"])
            self.next_check_at[pid] = time.time() + self._next_delay(pid)
            if r["first"]:
                stats["first"] += 1
            elif r["changed"] and r["changes"]:
                stats["changed"] += 1
                events.append(self._event_of(r["snap"], r["changes"]))

        self.state["cooldown_until"] = self.cooldown_until if self.in_cooldown() else 0
        save_state(self.state, self.log)
        return {"stats": stats, "events": events, "snaps": snaps, "gap": gap,
                "first_run": not last, "skipped_cooldown": False}

    def run_once(self) -> dict:
        """Che do --cron: quet 1 luot roi thoat.

        - Lan dau, hoac may vua tat lau (>= SESSION_GAP_MINUTES) => coi la VUA MO TOOL:
          gui bao cao "danh sach phat nao co video bi xoa" + tom tat thay doi ke tu lan truoc.
        - Cac nhip tu dong moi 5 phut: CHI bao khi co thay doi, khong on ao.
        """
        res = self.scan_all(force=True)
        stats, events, snaps = res["stats"], res["events"], res["snaps"]
        if res.get("skipped_cooldown"):
            return stats
        gap = res.get("gap") or 0
        is_start = bool(res["first_run"]) or gap >= SESSION_GAP_MINUTES * 60
        if self.cfg.get("chat_ids"):
            if is_start:
                self.tg.send_many(self.cfg["chat_ids"], build_report_message(snaps))
                if not res["first_run"]:
                    self.tg.send_many(self.cfg["chat_ids"],
                                      [build_summary_message(gap, len(snaps), events)])
                    self.log(f"Vừa mở tool lại (cách {fmt_gap(gap)}): gửi báo cáo + tóm tắt "
                             f"({len(events)} danh sách phát thay đổi)")
            elif events:
                self._send_changes(events)
        self.state["last_run"] = time.time()
        save_state(self.state, self.log)
        self.log(f"Lượt quét xong: {stats['checked']} danh sách phát, "
                 f"thay đổi {stats['changed']}, lỗi {stats['errors']}")
        return stats

    # --- che do mo cua so: quet ngay roi cu 5 phut ------------------------
    def run(self):
        pls = self.playlists()
        if not pls:
            self.log("Chưa có danh sách phát nào trong playlist.txt.", "WARN")
        self.log(f"Bắt đầu: {len(pls)} danh sách phát · quét ngay 1 lượt, sau đó mỗi "
                 f"{self.cfg.get('check_interval_minutes')} phút")

        res = self.scan_all(force=True)                    # quet ngay khi mo tool
        if self.cfg.get("chat_ids") and res["snaps"]:
            self.tg.send_many(self.cfg["chat_ids"], build_report_message(res["snaps"]))
            if res["gap"] is not None and not res["first_run"]:
                self.tg.send_many(self.cfg["chat_ids"],
                                  [build_summary_message(res["gap"], len(res["snaps"]), res["events"])])
        self.state["last_run"] = time.time()
        save_state(self.state, self.log)

        t = time.time()
        for idx, pl in enumerate(self.playlists()):
            self.next_check_at.setdefault(self._pid(pl), t + idx * 2)

        while not self.stop_event.is_set():
            if self.paused:
                time.sleep(1)
                continue
            if self.in_cooldown():
                self.stop_event.wait(min(30.0, max(0.5, self.cooldown_until - time.time())))
                continue
            if self.force_check.is_set():
                self.force_check.clear()
                now = time.time()
                for pl in self.playlists():
                    self.next_check_at[self._pid(pl)] = now
            batch = []
            for pl in self.playlists():
                pid = self._pid(pl)
                if time.time() < self.next_check_at.get(pid, 0) or self.stop_event.is_set():
                    continue
                self._wait_min_gap()
                self._last_check_start = time.time()
                try:
                    r = self.check_one(pl)
                    if r["changed"] and r["changes"]:
                        batch.append(self._event_of(r["snap"], r["changes"]))
                    elif r["first"] and self.cfg.get("chat_ids"):
                        self.tg.send_many(self.cfg["chat_ids"], build_report_message([r["snap"]]))
                except Exception:
                    pass
                finally:
                    self.next_check_at[pid] = time.time() + self._next_delay(pid)
                if self.in_cooldown():
                    break
            if batch and self.cfg.get("chat_ids"):
                self._send_changes(batch)
            nxt = min([v for v in self.next_check_at.values()] or [time.time() + 5])
            self.stop_event.wait(max(0.5, min(5.0, nxt - time.time())))

    def stop(self):
        self.stop_event.set()


# ===========================================================================
# 7. LENH TELEGRAM
# ===========================================================================

HELP_TEXT = """🤖 BOT GIÁM SÁT DANH SÁCH PHÁT YOUTUBE

Bot quét ngay khi mở tool, sau đó cứ 5 phút quét lại 1 lần.
Có thay đổi mới báo (chỉ số lượng), không có gì thì im lặng.

LỆNH:
/status — tình trạng bot
/lists — danh sách phát đang theo dõi
/check — quét lại ngay bây giờ
/report — gửi lại báo cáo hiện tại
/add <link> — thêm danh sách phát (ghi vào playlist.txt)
/remove <số|link> — bỏ theo dõi
/on <số> · /off <số> — bật/tắt theo dõi 1 danh sách
/pause · /resume — tạm dừng / chạy lại
/help — trợ giúp"""


class Commands:
    def __init__(self, cfg: dict, monitor: Monitor, tg: Telegram, state: dict, log: Log):
        self.cfg = cfg
        self.mon = monitor
        self.tg = tg
        self.state = state
        self.log = log

    def _authorized(self, chat_id, chat) -> bool:
        cids = self.cfg.get("chat_ids") or []
        if chat_id in cids:
            return True
        if not cids:
            cids.append(chat_id)
            self.cfg["chat_ids"] = cids
            save_chat_ids(self.cfg, self.state, self.log)
            name = (chat or {}).get("first_name") or (chat or {}).get("title") or chat_id
            self.log(f"Đã liên kết Telegram chat_id={chat_id} ({name})")
            return True
        return False

    def handle(self, chat_id, text: str, chat: dict):
        if not text.startswith("/"):
            return
        if not self._authorized(chat_id, chat):
            self.tg.send(chat_id, "⛔ Bạn không phải chủ bot này.")
            return
        parts = text.split()
        cmd = parts[0].split("@")[0].lower()
        args = parts[1:]

        if cmd in ("/start", "/help"):
            self.tg.send(chat_id, HELP_TEXT)
            if cmd == "/start":
                self.tg.send(chat_id, f"✅ Đã kết nối. Đang theo dõi "
                                      f"{len(self.mon.playlists())} danh sách phát.")
        elif cmd == "/status":
            self.tg.send(chat_id, self._status_text())
        elif cmd == "/lists":
            self.tg.send(chat_id, self._lists_text())
        elif cmd == "/check":
            self.mon.force_check.set()
            self.tg.send(chat_id, "🔍 Đang quét lại toàn bộ…")
        elif cmd == "/report":
            snaps = list(self.mon.snap_cache.values())
            if not snaps:
                self.tg.send(chat_id, "Chưa có dữ liệu, thử /check trước.")
            else:
                self.tg.send_many([chat_id], build_report_message(snaps))
        elif cmd == "/add":
            if not args:
                self.tg.send(chat_id, "Dùng: /add <link danh sách phát>")
                return
            pid = normalize_playlist_input(args[0])
            if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", pid or ""):
                self.tg.send(chat_id, "❌ Link không hợp lệ.")
                return
            if any(normalize_playlist_input(p.get("url", "")) == pid for p in self.mon.store.items):
                self.tg.send(chat_id, "ℹ️ Danh sách phát này đã có.")
                return
            self.mon.store.add(pid, " ".join(args[1:]).strip())
            self.mon.force_check.set()
            self.tg.send(chat_id, f"✅ Đã thêm {pid} vào playlist.txt. Đang quét…")
        elif cmd in ("/remove", "/del"):
            self._remove(chat_id, args[0] if args else "")
        elif cmd in ("/on", "/off"):
            self._toggle(chat_id, args[0] if args else "", cmd == "/on")
        elif cmd == "/pause":
            self.mon.paused = True
            self.tg.send(chat_id, "⏸ Đã tạm dừng. Gõ /resume để chạy lại.")
        elif cmd == "/resume":
            self.mon.paused = False
            self.mon.force_check.set()
            self.tg.send(chat_id, "▶️ Đã chạy lại.")
        else:
            self.tg.send(chat_id, "Không hiểu lệnh. Gõ /help.")

    def _status_text(self) -> str:
        pls = self.mon.playlists()
        bad_total = sum(int(s.get("bad") or 0) for s in self.mon.snap_cache.values())
        lines = [f"🤖 Tình trạng bot — {now_str()}",
                 f"• Danh sách phát: {len(pls)} (file {self.mon.store.path.name})",
                 f"• Quét mỗi {self.cfg.get('check_interval_minutes')} phút",
                 f"• Trạng thái: {'⏸ tạm dừng' if self.mon.paused else '▶️ đang chạy'}",
                 f"• Tổng video bị xoá hiện tại: {bad_total}"]
        if self.mon.in_cooldown():
            con = int(self.mon.cooldown_until - time.time())
            lines.append(f"⏸ Đang nghỉ do YouTube chặn — thử lại sau {con // 60} phút {con % 60} giây")
        errs = [f"{k[:20]}…: {v[:70]}" for k, v in self.mon.last_error.items()]
        if errs:
            lines.append("⚠️ Lỗi gần đây:")
            lines += [f"   – {e}" for e in errs[:5]]
        return "\n".join(lines)

    def _lists_text(self) -> str:
        all_pls = self.mon.store.items
        if not all_pls:
            return ("Chưa có danh sách phát nào.\n"
                    f"• Mở file {self.mon.store.path.name} và dán link vào, hoặc\n"
                    "• Dùng /add <link>")
        lines = [f"📋 DANH SÁCH PHÁT (file {self.mon.store.path.name})"]
        for i, p in enumerate(all_pls, 1):
            pid = normalize_playlist_input(p.get("url", ""))
            info = (self.state.get("playlists") or {}).get(pid) or {}
            name = p.get("name") or info.get("name") or "(chưa quét)"
            bad = info.get("bad")
            total = info.get("total")
            stat = f"{bad}/{total} video bị xoá" if bad is not None else "chưa có dữ liệu"
            flag = "⏸" if p.get("enabled", True) is False else "▶️"
            lines.append(f"{flag} {i}. {name} — {stat}")
        return "\n".join(lines)

    def _remove(self, chat_id, arg: str):
        pls = self.mon.store.items
        target = None
        if arg.isdigit() and 1 <= int(arg) <= len(pls):
            target = pls[int(arg) - 1]
        else:
            pid = normalize_playlist_input(arg)
            target = next((p for p in pls if normalize_playlist_input(p.get("url", "")) == pid), None)
        if not target:
            self.tg.send(chat_id, "❌ Không tìm thấy. Dùng: /remove <số> hoặc /remove <link>")
            return
        pid = normalize_playlist_input(target.get("url", ""))
        if not self.mon.store.remove_pid(pid):
            self.tg.send(chat_id, "❌ Không bỏ được (file có thể đang bị khoá).")
            return
        (self.state.get("playlists") or {}).pop(pid, None)
        save_state(self.state, self.log)
        self.mon.snap_cache.pop(pid, None)
        self.mon.next_check_at.pop(pid, None)
        self.tg.send(chat_id, f"🗑 Đã bỏ theo dõi {pid}.")

    def _toggle(self, chat_id, arg: str, enabled: bool):
        pls = self.mon.store.items
        if not arg.isdigit() or not (1 <= int(arg) <= len(pls)):
            self.tg.send(chat_id, "Dùng: /on <số> · /off <số> (xem số bằng /lists)")
            return
        p = pls[int(arg) - 1]
        pid = normalize_playlist_input(p.get("url", ""))
        if not self.mon.store.set_enabled(pid, enabled):
            self.tg.send(chat_id, "❌ Không đổi được trạng thái.")
            return
        if enabled:
            self.mon.force_check.set()
        else:
            self.mon.next_check_at.pop(pid, None)
        self.tg.send(chat_id, ("▶️ Đã bật" if enabled else "⏸ Đã tắt") + f" theo dõi: {p.get('name') or pid}")


# ===========================================================================
# 8. RENDER.COM — HEALTH SERVER + SELF-PING
# ===========================================================================

class _HealthHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"OK - YouTube Playlist Monitor\n"
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            pass

    def do_HEAD(self):
        try:
            self.send_response(200)
            self.end_headers()
        except Exception:
            pass

    def log_message(self, *a, **k):
        # tat log HTTP de khong lam ban console
        pass


def start_health_server(log: Log):
    """Render web service can mo $PORT va tra 200. Neu khong co PORT thi bo qua."""
    port = int(os.environ.get("PORT", "0") or 0)
    if not port:
        return None
    try:
        httpd = http.server.ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
        threading.Thread(target=httpd.serve_forever, name="health", daemon=True).start()
        log(f"Health server đang mở ở cổng {port} (Render)")
        return httpd
    except Exception as e:
        log(f"Không mở được health server cổng {port}: {e}", "WARN")
        return None


def start_self_ping(log: Log):
    """Ping chinh minh de Render free tier khong sleep (mac dinh moi 10 phut)."""
    if SELF_PING_SECONDS <= 0:
        log("SELF_PING_SECONDS=0 → tắt self-ping")
        return
    url = (os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_PING_URL") or "").strip()
    if not url:
        log("Không có RENDER_EXTERNAL_URL → bỏ qua self-ping (bình thường khi chạy local).")
        return
    url = url.rstrip("/") + "/"

    def loop():
        while True:
            time.sleep(SELF_PING_SECONDS)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "self-ping"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    r.read(64)
            except Exception:
                pass

    threading.Thread(target=loop, name="self-ping", daemon=True).start()
    log(f"Self-ping mỗi {SELF_PING_SECONDS}s → {url}")


# ===========================================================================
# 9. SELFTEST (khong can mang)
# ===========================================================================

def run_selftest(verbose=True) -> int:
    fails = []

    def check(cond, label):
        if verbose:
            print(("  PASS  " if cond else "  FAIL  ") + label)
        if not cond:
            fails.append(label)

    print("== SELFTEST: logic quet danh sach phat ==")

    # 1. Doc con so YouTube ghi
    data = {"a": {"alerts": [{"alertRenderer": {"text": {"simpleText": "3 unavailable videos are hidden"}}}]}}
    hi1 = extract_hidden_info(data, "")
    check(hi1["numbered"] and hi1["count"] == 3, "Doc 'N unavailable videos are hidden' -> dung so")
    hi2 = extract_hidden_info({"a": {"alerts": [{"t": {"simpleText": "Unavailable videos are hidden"}}]}}, "")
    check(hi2["banner"] and not hi2["numbered"], "Thong bao khong co so => banner=True, numbered=False")
    hi3 = extract_hidden_info({"a": {"x": "khong lien quan"}}, "")
    check(not hi3["banner"], "Khong co thong bao => banner=False")
    check(extract_total_videos({"x": {"pageHeaderViewModel": {"t": {"simpleText": "105 videos"}}}}) == 105,
          "Doc tong so video")

    # 2. Cong thuc so video bi xoa: max(an, tong - so muc hien)
    def fake_info(numbered, count, banner, total, listed, pid="PLaaaaaaaaaaaaaaaaaaaaaa"):
        missing = max(0, total - listed)
        bad = count if numbered else (missing if banner else 0)
        return {"pid": pid, "name": "DS", "owner": "", "total": total, "hidden": count,
                "hidden_numbered": numbered, "hidden_banner": banner, "hidden_raw": "",
                "listed": listed, "bad": bad, "bad_estimated": bool(banner and not numbered),
                "ids": [], "url": "u"}
    check(fake_info(True, 3, True, 80, 77)["bad"] == 3, "YouTube ghi 3 => 3 video bi xoa")
    check(fake_info(True, 41, True, 105, 64)["bad"] == 41, "YouTube ghi 41 => 41 video bi xoa")
    check(fake_info(True, 70, True, 107, 37)["bad"] == 70, "YouTube ghi 70 => 70 video bi xoa")
    check(fake_info(False, 0, True, 115, 109)["bad"] == 6,
          "Co thong bao nhung khong co so => uoc tinh 6 (tong 115 - hien 109)")
    check(fake_info(False, 0, False, 126, 123)["bad"] == 0,
          "KHONG co thong bao => 0 video bi xoa (khong dem muc thieu)")
    check(fake_info(False, 0, False, 183, 183)["bad"] == 0, "Khong co thong bao, du muc => 0")
    check(fake_info(True, 5, True, 104, 99)["bad"] == 5, "YouTube ghi 5 => 5")

    # 3. Ket luan "bi thay the" (theo mo ta: het video xoa + lech <=10 video)
    def snap(bad, total, ids):
        return {"pid": "p", "name": "DS", "total": total, "bad": bad, "ids": ids}
    old = snap(3, 80, ["a", "b", "c", "d"])
    new = snap(0, 80, ["a", "b", "x", "y", "z"])
    ch = diff_snapshots(old, new)
    check(ch["verdict"] == "replaced", "Het video bi xoa + tong khong doi => 'bi thay the'")
    check("bị thay thế" in describe_changes(ch), "Tin nhan ghi 'bi thay the'")
    check(diff_snapshots(snap(3, 80, []), snap(0, 70, []))["verdict"] == "replaced",
          "Tong lech 10 video => van coi la 'bi thay the'")
    check(diff_snapshots(snap(3, 80, []), snap(0, 69, []))["verdict"] != "replaced",
          "Tong lech 11 video => KHONG coi la 'bi thay the'")
    check(diff_snapshots(snap(3, 80, []), snap(1, 80, []))["verdict"] == "less_bad",
          "Con 1 video bi xoa => chua phai thay the het")

    # 4. Video duoc them / bi go
    ch2 = diff_snapshots(snap(0, 80, ["a", "b"]), snap(0, 82, ["a", "b", "c", "d"]))
    check(ch2["added"] == 2 and ch2["verdict"] is None, "Them 2 video => bao 'co 2 video duoc them'")
    check("được thêm" in describe_changes(ch2), "Tin nhan ghi 'co video duoc them'")
    ch3 = diff_snapshots(snap(0, 80, ["a", "b", "c"]), snap(0, 78, ["a"]))
    check(ch3["removed"] == 2, "Go 2 video => bao 'go 2 video'")
    ch4 = diff_snapshots(snap(0, 80, ["a", "b"]), snap(2, 80, ["a", "b"]))
    check(ch4["verdict"] == "more_bad" and "có thêm 2 video bị xoá" in describe_changes(ch4),
          "2 video moi bi xoa => bao dung")

    # 5. Khong doi => khong bao
    same = snap(3, 80, ["a", "b"])
    check(changes_empty(diff_snapshots(same, dict(same))), "Khong doi gi => khong bao")

    # 6. Tin nhan chi co so luong
    snaps = [{"name": "Nhac Viet", "bad": 3, "total": 80, "owner": "Kenh A", "pid": "p"}]
    msg = "\n".join(build_report_message(snaps))
    check("Nhac Viet" in msg and "3/80 video bị xoá" in msg, "Bao cao co ten + so luong")
    check("youtube.com/watch" not in msg and "#" not in msg, "Bao cao khong liet ke chi tiet video")
    chmsg = "\n".join(build_changes_message([("Nhac Viet", "3 video bị xoá đã bị thay thế", 0, 80)]))
    check("THAY ĐỔI" in chmsg and "0/80" in chmsg, "Tin thay doi chi co so luong")
    summ = build_summary_message(9 * 3600, 5, [("Nhac Viet", "có 2 video được thêm", 0, 82)])
    check("THAY ĐỔI TỪ LẦN CHẠY TRƯỚC (9 giờ)" in summ and "Nhac Viet" in summ,
          "Tom tat khi mo tool co thoi gian may tat + danh sach thay doi")

    # 7. Doc file playlist.txt
    items = parse_playlist_txt("# ghi chu\n\nPLaaaaaaaaaaaaaaaaaaaaaa\n"
                               "https://www.youtube.com/playlist?list=PLbbbbbbbbbbbbbbbbbbbbbb | Nhac Viet\n"
                               "!PLcccccccccccccccccccccc\nhttps://www.youtube.com/watch?v=x&list=PLdddddddddddddddddddddd\n"
                               "day khong phai link\n")
    check(len(items) == 4, "playlist.txt: bo ghi chu/dong trong/dong rac, bo trung")
    check(items[1]["name"] == "Nhac Viet", "playlist.txt: ho tro '<link> | Ten'")
    check(items[2]["enabled"] is False, "playlist.txt: dau '!' = tam tat")
    check(normalize_playlist_input("https://youtu.be/x?list=PLzzzzzzzzzzzzzzzzzzzzzz") == "PLzzzzzzzzzzzzzzzzzzzzzz",
          "Tach list id tu link")

    # 8. Chia tin nhan dai
    parts = chunk_message("x" * 9000)
    check(len(parts) >= 3 and all(len(p) <= TG_LIMIT for p in parts), "Chia tin nhan dai < 4096 ky tu")

    # 9. Nhan dien bi chan
    check(isinstance(RateLimitedError("429"), ScanError), "RateLimitedError la ScanError")

    # 10. Loi chung chi HTTPS (diet virus/VPN chan) - KHONG phai loi token
    check(is_ssl_cert_error("<urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify "
                            "failed: self-signed certificate in certificate chain (_ssl.c:1000)>"),
          "Nhan dien loi chung chi SSL (self-signed certificate in chain)")
    check(not is_ssl_cert_error("Unauthorized") and not is_ssl_cert_error("404 Not Found")
          and not is_ssl_cert_error("getUpdates timeout"),
          "Khong nham loi chung chi voi loi token/timeout")
    check("ALLOW_INSECURE_SSL" in ssl_advice() and "KHÔNG PHẢI TOKEN" in ssl_advice(),
          "Huong dan loi SSL noi ro khong phai loi token + cach bat ALLOW_INSECURE_SSL")
    check(len(SSL_STATE.contexts()) >= 1 and SSL_STATE.current() is not None,
          "Co san kho chung chi de dung")
    _n = len(SslFallback().contexts())
    _st = SslFallback()
    check(_st.advance() is (_n > 1), "Chi chuyen sang kho chung chi khac khi con kho khac")

    # 11. Render: PLAYLIST_URLS tu ENV duoc gop vao store
    try:
        _saved = globals().get("PLAYLIST_URLS_ENV", "")
        globals()["PLAYLIST_URLS_ENV"] = "https://www.youtube.com/playlist?list=PLenv00000000000000001 | Env List"
        _tmp_log = Log(enabled=False)
        _store = PlaylistStore(_tmp_log, path=Path(tempfile.gettempdir()) / "_no_such_pl.txt")
        check(len(_store.items) == 1 and _store.items[0]["name"] == "Env List",
              "PLAYLIST_URLS tu ENV duoc doc vao PlaylistStore")
        globals()["PLAYLIST_URLS_ENV"] = _saved
    except Exception as _e:
        check(False, f"PLAYLIST_URLS ENV test loi: {_e}")

    # 12. Log chi in console, KHONG ghi file
    try:
        _lg = Log(enabled=False)
        _lg("test message", "INFO")   # khong in, khong ghi
        check(not hasattr(_lg, "path") or getattr(_lg, "path", None) is None,
              "Log khong con thuoc tinh 'path' (khong ghi file)")
    except Exception as _e:
        check(False, f"Log test loi: {_e}")

    print()
    if fails:
        print(f"== KET QUA: {len(fails)} TEST FAIL ==")
        for f in fails:
            print("   - " + f)
        return 1
    print("== KET QUA: TAT CA TEST PASS ==")
    return 0


# ===========================================================================
# 10. MAIN
# ===========================================================================

def resolve_token(arg_token: str = "", interactive: bool = True) -> str:
    tok = (BOT_TOKEN or "").strip()
    if not is_placeholder(tok):
        return tok
    tok = (arg_token or os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
    if tok and not is_placeholder(tok):
        return tok
    if interactive and sys.stdin and sys.stdin.isatty():
        print()
        print("=" * 68)
        print(" CHƯA CÓ TOKEN BOT TELEGRAM")
        print(" Lấy token: Telegram → @BotFather → /newbot → copy token.")
        print("=" * 68)
        try:
            entered = input(" Dán token vào đây rồi Enter: ").strip()
        except (EOFError, KeyboardInterrupt):
            entered = ""
        if entered:
            print(" ⚠️ Token chỉ dùng cho lần chạy này.")
            print(f'    Hãy dán vào bot.py:  BOT_TOKEN = "{entered}"')
            return entered
    return ""


def build_config() -> dict:
    cfg = {"check_interval_minutes": CHECK_MINUTES, "confirm_changes": CONFIRM_CHANGES,
           "report_at_start": True, "chat_ids": []}
    cid = parse_chat_id(CHAT_ID)
    if cid is not None:
        cfg["chat_ids"] = [cid]
    return cfg


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    ap = argparse.ArgumentParser(description="Bot Telegram giám sát danh sách phát YouTube")
    ap.add_argument("--selftest", action="store_true", help="chạy test logic offline rồi thoát")
    ap.add_argument("--once", action="store_true", help="quét 1 lần, in ra màn hình, không gửi Telegram")
    ap.add_argument("--cron", action="store_true", help="quét 1 lượt rồi thoát (Task Scheduler)")
    ap.add_argument("--full", action="store_true", help="quét lại tất cả ngay")
    ap.add_argument("--tim-chat-id", action="store_true", help="tìm chat_id của bạn")
    ap.add_argument("--token", help="token bot (khỏi sửa bot.py)")
    ap.add_argument("--dump", metavar="URL", help="xem dữ liệu 1 danh sách phát")
    ap.add_argument("--dry-run", action="store_true", help="chạy thử, in tin nhắn ra màn hình")
    ap.add_argument("--check-ssl", action="store_true",
                    help="kiểm tra kết nối HTTPS (khi bị lỗi chứng chỉ/diệt virus chặn)")
    ap.add_argument("--quiet", action="store_true", help="không in log ra màn hình")
    args = ap.parse_args()

    if args.selftest:
        raise SystemExit(run_selftest())

    if args.check_ssl:
        raise SystemExit(cmd_check_ssl(args))

    log = Log(enabled=not args.quiet)
    global GLOBAL_LOG
    GLOBAL_LOG = log

    # Render: mo cong + self-ping
    _health = start_health_server(log)
    start_self_ping(log)

    cfg = build_config()
    store = PlaylistStore(log)
    if (not store.path.exists()) and (not PLAYLIST_URLS_ENV) and (not args.tim_chat_id):
        print(f"\n[!] Chưa thấy file {store.path.name} và cũng không có ENV PLAYLIST_URLS.")
        print(f"    Tạo file {store.path.name} cạnh bot.py rồi dán link danh sách phát vào, "
              "mỗi dòng 1 link:")
        print("        https://www.youtube.com/playlist?list=PLxxxxxxxxxxxxxxxx")
        print("        https://www.youtube.com/playlist?list=PLyyyyyyyyyyyyyyyy | Nhac Viet")
        print("    Hoặc đặt ENV PLAYLIST_URLS (mỗi dòng 1 link).")
        if _health is not None:
            try: _health.shutdown()
            except Exception: pass
        raise SystemExit(0)

    if args.tim_chat_id:
        token = resolve_token(args.token, interactive=False)
        if not token:
            print("Chưa có token. Dán token vào BOT_TOKEN ở đầu bot.py (hoặc ENV) rồi chạy lại.")
            raise SystemExit(1)
        cid = find_chat_id(token, log)
        raise SystemExit(0 if cid else 1)

    if args.dump:
        try:
            snap = fetch_playlist(args.dump, cfg, log)
        except Exception as e:
            print(f"LỖI: {e}")
            raise SystemExit(1)
        print(f"Tên            : {snap['name']}")
        print(f"Chủ kênh       : {snap['owner']}")
        print(f"Tổng video     : {snap['total']}")
        if snap.get("hidden_numbered"):
            print(f"YouTube ghi     : {snap['hidden']} unavailable videos are hidden")
        elif snap.get("hidden_banner"):
            print("YouTube ghi     : có thông báo ẩn video nhưng KHÔNG nêu số → ước tính")
        else:
            print("YouTube ghi     : không có thông báo video bị ẩn")
        print(f"Hiện trong DS  : {snap['listed']}")
        print(f"=> BỊ XOÁ      : {snap['bad']} video")
        print(f"URL            : {snap['url']}")
        raise SystemExit(0)

    if args.once:
        pls = store.active()
        if not pls:
            print(f"{store.path.name} chưa có link nào (và ENV PLAYLIST_URLS rỗng).")
            raise SystemExit(1)
        snaps, errs = [], 0
        for pl in pls:
            try:
                snap = fetch_playlist(pl["url"], cfg, log)
                if pl.get("name"):
                    snap["name"] = pl["name"]
                snaps.append(snap)
                print(f"OK  {snap['name'][:45]:47} {snap['bad']:>4}/{snap['total']:<5} video bị xoá")
            except Exception as e:
                errs += 1
                print(f"LỖI {pl.get('url')}: {str(e)[:80]}")
        print()
        for msg in build_report_message(snaps):
            print(msg)
            print()
        print(f"(Đã quét {len(snaps)} danh sách phát, lỗi {errs})")
        raise SystemExit(0)

    token = resolve_token(args.token)
    if not token:
        print("\n[!] Chưa có token Telegram.")
        print("    Đặt ENV BOT_TOKEN, hoặc dán vào BOT_TOKEN ở đầu file (lấy ở @BotFather).")
        if _health is not None:
            try: _health.shutdown()
            except Exception: pass
        raise SystemExit(1)

    tg = Telegram(token, log, dry_run=args.dry_run)
    me = tg.get_me()
    if not me.get("ok") and not args.dry_run:
        desc = str(me.get("description") or "")
        print()
        if me.get("ssl") or is_ssl_cert_error(desc):
            print("[LỖI] Không kết nối được Telegram: chứng chỉ HTTPS bị thay đổi giữa đường.")
            print("      (chi tiết: %s)" % desc[:160])
            print(ssl_advice())
            print("      Sau khi sửa xong, kiểm tra lại:  python bot.py --check-ssl")
        elif "401" in desc or "Unauthorized" in desc:
            print("[LỖI] Token SAI hoặc đã bị thu hồi (Telegram trả về 401 Unauthorized).")
            print("      Lấy lại token: mở Telegram → @BotFather → /mybots → chọn bot → API Token.")
        elif "404" in desc or "Not Found" in desc:
            print("[LỖI] Token sai định dạng (Telegram trả về 404). Token phải giống:")
            print("      1234567890:AAExxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        elif me.get("net"):
            print("[LỖI] Không kết nối được tới Telegram (mạng/WiFi). Kiểm tra mạng rồi chạy lại.")
            print("      Chi tiết: %s" % desc[:160])
        else:
            print(f"[LỖI] Không kết nối được Telegram: {desc[:200]}")
        if _health is not None:
            try: _health.shutdown()
            except Exception: pass
        raise SystemExit(1)
    if me.get("ok") and me.get("result"):
        log(f"Đã kết nối bot: @{me['result'].get('username')}")

    state = load_state(log)
    merge_chat_ids(cfg, state, log)
    monitor = Monitor(cfg, state, tg, log, store=store)
    commands = Commands(cfg, monitor, tg, state, log)
    tg.on_command(commands.handle)

    log(f"Nguồn danh sách phát: {store.path.name}"
        + (" + ENV PLAYLIST_URLS" if PLAYLIST_URLS_ENV else "")
        + f" · đang theo dõi {len(store.active())} danh sách phát")

    if args.cron or args.full:
        if not cfg.get("chat_ids"):
            log("Chưa có CHAT_ID: điền CHAT_ID ở đầu bot.py (hoặc ENV) hoặc chạy "
                "'python bot.py --tim-chat-id'.", "WARN")
        monitor.force_full = True
        try:
            tg.poll_once(state)
        except Exception:
            pass
        stats = monitor.run_once()
        tg.flush(15)
        save_state(state, log)
        log(f"Xong lượt quét ({stats['checked']} danh sách phát, {stats['changed']} thay đổi).")
        if _health is not None:
            try: _health.shutdown()
            except Exception: pass
        raise SystemExit(0)

    tg.start()
    stop = threading.Event()

    def _sig(*_):
        stop.set()

    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(s, _sig)
        except Exception:
            pass

    th = threading.Thread(target=monitor.run, name="monitor", daemon=True)
    th.start()

    if not cfg.get("chat_ids"):
        print("\n>> Chưa có chat_id. Điền CHAT_ID ở đầu bot.py (hoặc ENV) hoặc chạy "
              "'python bot.py --tim-chat-id'.\n")
    log("Đang chạy. Nhấn Ctrl+C để dừng.")

    try:
        while not stop.is_set() and th.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        stop.set()
    monitor.stop()
    tg.stop()
    save_state(state, log)
    log("Đã dừng bot.")
    if _health is not None:
        try: _health.shutdown()
        except Exception: pass


if __name__ == "__main__":
    main()