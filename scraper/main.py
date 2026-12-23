"""Main runner for fetching KPSS announcements, updating JSON data, and notifying Telegram."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

from scraper.sources import (
    fetch_csb_yerel,
    fetch_kadro_atlasi,
    fetch_kamuilan_sbb,
    fetch_kariyer_kapisi,
    fetch_osym,
    merge_listings,
)
from scraper.telegram_notifier import (
    filter_for_telegram,
    format_batch_messages,
    format_welcome_message,
    send_telegram_message,
    send_test_message,
)
from scraper.text_utils import now_tr_iso, today_tr

SEEN_RETENTION_DAYS = 120


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _prune_seen(seen_map: dict[str, str], ref_date: dt.date) -> dict[str, str]:
    pruned: dict[str, str] = {}
    for item_id, seen_date_str in seen_map.items():
        try:
            seen_dt = dt.date.fromisoformat(seen_date_str[:10])
            if (ref_date - seen_dt).days <= SEEN_RETENTION_DAYS:
                pruned[item_id] = seen_date_str[:10]
        except ValueError:
            pruned[item_id] = ref_date.isoformat()
    return pruned


def _collect_all() -> tuple[list[list[dict[str, Any]]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Fetch all configured sources defensively so one failure does not break the run."""
    kaynak_durumlari: dict[str, dict[str, Any]] = {}
    official_lists: list[list[dict[str, Any]]] = []
    agg_items: list[dict[str, Any]] = []

    def _run_official(name: str, fn) -> None:
        try:
            items = fn()
            official_lists.append(items)
            kaynak_durumlari[name] = {"durum": "ok", "adet": len(items), "resmi": True}
            print(f"[kaynak] {name}: {len(items)} ilan")
        except Exception as err:
            kaynak_durumlari[name] = {"durum": f"hata:{type(err).__name__}", "adet": 0, "resmi": True}
            print(f"[kaynak] {name}: HATA -> {type(err).__name__}: {err}")

    _run_official("Kariyer Kapısı", fetch_kariyer_kapisi)
    _run_official("Yerel Yönetimler (ÇŞB)", fetch_csb_yerel)
    _run_official("ÖSYM", fetch_osym)

    try:
        sbb_items, sbb_status = fetch_kamuilan_sbb()
        if sbb_items:
            official_lists.append(sbb_items)
        kaynak_durumlari["Kamu İlan (SBB)"] = {
            "durum": sbb_status,
            "adet": len(sbb_items),
            "resmi": True,
        }
        print(f"[kaynak] Kamu İlan (SBB): {len(sbb_items)} ilan ({sbb_status})")
    except Exception as err:
        kaynak_durumlari["Kamu İlan (SBB)"] = {
            "durum": f"hata:{type(err).__name__}",
            "adet": 0,
            "resmi": True,
        }
        print(f"[kaynak] Kamu İlan (SBB): HATA -> {type(err).__name__}: {err}")

    try:
        agg_items = fetch_kadro_atlasi()
        kaynak_durumlari["Kadro Atlası"] = {"durum": "ok", "adet": len(agg_items), "resmi": False}
        print(f"[kaynak] Kadro Atlası (RG + İŞKUR + BB): {len(agg_items)} açık ilan")
    except Exception as err:
        kaynak_durumlari["Kadro Atlası"] = {"durum": f"hata:{type(err).__name__}", "adet": 0, "resmi": False}
        print(f"[kaynak] Kadro Atlası: HATA -> {type(err).__name__}: {err}")

    return official_lists, agg_items, kaynak_durumlari


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="KPSS ilanlarını tara ve Telegram bildirimi gönder")
    parser.add_argument("--out-dir", default="data", help="JSON çıktı klasörü (varsayılan: data)")
    parser.add_argument("--dry-run", action="store_true", help="Dosya yazmadan ve Telegram göndermeden önizle")
    parser.add_argument("--no-notify", action="store_true", help="JSON dosyalarını yaz ama Telegram gönderme")
    parser.add_argument("--test-telegram", action="store_true", help="Yalnızca Telegram test mesajı gönder")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    site_url = os.environ.get("SITE_URL", "").strip()
    tg_filter = os.environ.get("TELEGRAM_FILTRE", "").strip()

    if args.test_telegram:
        if not token or not chat_id:
            print("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil.", file=sys.stderr)
            return 1
        ok = send_test_message(token, chat_id, site_url=site_url)
        print("Test bildirimi gönderildi." if ok else "Test bildirimi gönderilemedi.")
        return 0 if ok else 1

    out_dir = Path(args.out_dir)
    ilanlar_path = out_dir / "ilanlar.json"
    gorulen_path = out_dir / "gorulen.json"
    today = today_tr()

    prev_data = _load_json(ilanlar_path, {})
    previous_items = prev_data.get("ilanlar", []) if isinstance(prev_data, dict) else []

    raw_seen = _load_json(gorulen_path, None)
    is_first_run = raw_seen is None
    if isinstance(raw_seen, dict):
        seen_map: dict[str, str] = {str(k): str(v) for k, v in raw_seen.items()}
    elif isinstance(raw_seen, list):
        seen_map = {str(k): today.isoformat() for k in raw_seen}
    else:
        seen_map = {}

    official_lists, agg_items, kaynak_durumlari = _collect_all()
    merged = merge_listings(official_lists, agg_items, previous_items=previous_items, ref_date=today)

    if not merged:
        print("HATA: Hiçbir kaynaktan geçerli ilan alınamadı; mevcut veri korunuyor.", file=sys.stderr)
        return 1

    yeni_ilanlar = [item for item in merged if item["id"] not in seen_map]
    print(f"[özet] toplam güncel ilan: {len(merged)} | yeni ilan: {len(yeni_ilanlar)} | ilk çalışma: {is_first_run}")

    payload = {
        "guncelleme": now_tr_iso(),
        "toplam": len(merged),
        "kaynakDurumlari": kaynak_durumlari,
        "ilanlar": merged,
    }

    if is_first_run:
        messages = [format_welcome_message(len(merged), kaynak_durumlari, site_url=site_url)]
    else:
        filtered_new = filter_for_telegram(yeni_ilanlar, tg_filter)
        if tg_filter:
            print(f"[telegram] filtre '{tg_filter}' sonrası: {len(filtered_new)}/{len(yeni_ilanlar)} ilan")
        messages = format_batch_messages(filtered_new, site_url=site_url)

    if args.dry_run:
        print("\n=== DRY RUN TELEGRAM ÖNİZLEME ===")
        for idx, msg in enumerate(messages, 1):
            print(f"--- Mesaj {idx} ({len(msg)} karakter) ---")
            print(msg)
        return 0

    for item in merged:
        seen_map.setdefault(item["id"], today.isoformat())
    pruned_seen = _prune_seen(seen_map, today)

    _save_json(ilanlar_path, payload)
    _save_json(gorulen_path, dict(sorted(pruned_seen.items())))
    print(f"[kayıt] {ilanlar_path} ve {gorulen_path} güncellendi.")

    if args.no_notify:
        print("[telegram] --no-notify aktif, bildirim atlandı.")
        return 0

    if not token or not chat_id:
        print("[telegram] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID tanımlı değil, bildirim atlandı.")
        return 0

    sent = 0
    for msg in messages:
        if send_telegram_message(token, chat_id, msg):
            sent += 1
    print(f"[telegram] {sent}/{len(messages)} mesaj gönderildi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
