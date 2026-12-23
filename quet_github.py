#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quet tat ca danh sach phat trong playlist.txt va ghi ket qua ra file (cho GitHub Actions).

    python quet_github.py

- Ghi ket_qua.json (cho Claude doc) va ket_qua.md (cho nguoi xem tren GitHub).
- Chi ghi lai file khi so video bi xoa / tong so video cua it nhat 1 danh sach phat thay doi,
  nen khong co gi moi thi khong tao commit.
- Danh sach phat doc loi lan nay thi giu nguyen so cu (khong bao nham).
- Khong can token, khong gui Telegram. Dung lai ham quet cua bot.py.
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import bot  # noqa: E402
F_JSON = BASE / "ket_qua.json"
F_MD = BASE / "ket_qua.md"


def bay_gio():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def doc_cu():
    if F_JSON.exists():
        try:
            return json.loads(F_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"playlists": {}}


def quet_mot(url):
    s = bot.fetch_playlist(url)
    return {"bi_xoa": int(s.get("bad") or 0), "tong": int(s.get("total") or 0),
            "con_hien": int(s.get("listed") or 0), "uoc_tinh": bool(s.get("bad_estimated")),
            "ten_yt": s.get("name") or ""}


def so_lieu(x):
    return (x.get("bi_xoa"), x.get("tong"))


def main():
    log = bot.Log(enabled=True)
    store = bot.PlaylistStore(log)
    pls = store.load(quiet=True)
    pls = [p for p in pls if p.get("enabled", True) is not False]
    if not pls:
        print("playlist.txt chua co link nao")
        return 1

    cu = doc_cu()
    cu_pl = cu.get("playlists") or {}
    moi_pl, loi = {}, []
    doi = 0
    for p in pls:
        pid = bot.normalize_playlist_input(p.get("url", ""))
        old = cu_pl.get(pid)
        try:
            r = quet_mot(p["url"])
            if old and so_lieu(r) != so_lieu(old):
                time.sleep(2)            # doc lai xac nhan, tranh bao nham
                r = quet_mot(p["url"])
        except Exception as e:
            loi.append(f"{pid}: {str(e)[:120]}")
            if old:
                moi_pl[pid] = old
            continue
        ten = p.get("name") or r["ten_yt"] or pid
        entry = {"ten": ten, "bi_xoa": r["bi_xoa"], "uoc_tinh": r["uoc_tinh"],
                 "tong": r["tong"], "con_hien": r["con_hien"],
                 "link": f"https://www.youtube.com/playlist?list={pid}"}
        if old and so_lieu(old) == so_lieu(entry):
            entry["thay_doi_luc"] = old.get("thay_doi_luc") or bay_gio()
        else:
            entry["thay_doi_luc"] = bay_gio()
            doi += 1
            if old:
                print(f"THAY DOI {ten}: bi xoa {old.get('bi_xoa')} -> {entry['bi_xoa']}, "
                      f"tong {old.get('tong')} -> {entry['tong']}")
        moi_pl[pid] = entry

    so_bo = len(set(cu_pl) - set(moi_pl))
    print(f"Da quet {len(pls)} danh sach phat, thay doi {doi}, bo {so_bo}, loi {len(loi)}")
    for l in loi:
        print("LOI", l)

    if not doi and not so_bo and F_JSON.exists():
        print("Khong co gi moi -> khong ghi file")
        return 0

    out = {"phien_ban": 1, "cap_nhat_luc": bay_gio(), "so_playlist": len(moi_pl),
           "playlists": moi_pl}
    F_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    bad = sorted((v for v in moi_pl.values() if v["bi_xoa"] > 0), key=lambda v: -v["bi_xoa"])
    md = [f"# Kết quả quét ({out['cap_nhat_luc']})", "",
          f"{len(bad)}/{len(moi_pl)} danh sách phát đang có video bị xoá.", ""]
    if bad:
        md += ["| Danh sách phát | Bị xoá | Tổng | Đổi lúc |", "|---|---|---|---|"]
        for v in bad:
            est = " (ước tính)" if v["uoc_tinh"] else ""
            md.append(f"| [{v['ten']}]({v['link']}) | {v['bi_xoa']}{est} | {v['tong']} | {v['thay_doi_luc']} |")
    F_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("Da ghi ket_qua.json + ket_qua.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
