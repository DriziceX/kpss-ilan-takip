"""Telegram Bot API notifier using Python stdlib only."""

from __future__ import annotations

import html
import json
import urllib.error
import urllib.request
from typing import Any

from scraper.text_utils import ascii_fold

TELEGRAM_MAX_LEN = 4096

CATEGORY_ICONS = {
    "Merkezi (ÖSYM)": "🏛",
    "Memur (A/B Grubu)": "📋",
    "Sözleşmeli (4/B)": "📝",
    "Belediye": "🏙",
    "İşçi / İŞKUR": "🛠",
    "Askeri / Güvenlik": "🛡",
    "Diğer Kamu": "📢",
}


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _format_date_tr(iso_date: str | None) -> str:
    if not iso_date or len(iso_date) < 10:
        return ""
    parts = iso_date[:10].split("-")
    if len(parts) != 3:
        return iso_date
    return f"{parts[2]}.{parts[1]}.{parts[0]}"


def filter_for_telegram(items: list[dict[str, Any]], filter_expr: str) -> list[dict[str, Any]]:
    """Filter listings by optional comma-separated Turkish-normalized keywords."""
    raw = (filter_expr or "").strip()
    if not raw:
        return items
    keywords = [ascii_fold(tok.strip()) for tok in raw.split(",") if tok.strip()]
    if not keywords:
        return items
    matched: list[dict[str, Any]] = []
    for item in items:
        haystack = ascii_fold(
            " ".join(
                [
                    item.get("kurum") or "",
                    item.get("baslik") or "",
                    item.get("kategori") or "",
                    item.get("kaynak") or "",
                    " ".join(item.get("egitim") or []),
                    " ".join(item.get("puanTurleri") or []),
                ]
            )
        )
        if any(kw in haystack for kw in keywords):
            matched.append(item)
    return matched


def format_welcome_message(total: int, kaynak_ozet: dict[str, Any], site_url: str = "") -> str:
    """Format the one-time initial message sent when gorulen.json is created."""
    lines = [
        "<b>✅ KPSS İlan Takibi Başladı</b>",
        "",
        f"İlk taramada <b>{total} güncel ilan</b> kayıt altına alındı.",
        "Bundan sonra yalnızca yeni yayımlanan ilanlar bildirilecek.",
        "",
        "<b>Kaynak Özeti:</b>",
    ]
    for name, info in kaynak_ozet.items():
        if isinstance(info, dict):
            durum = info.get("durum", "ok")
            adet = info.get("adet", 0)
            if durum == "ok":
                lines.append(f"• {_esc(name)}: {adet} ilan")
            elif durum == "engelli_yurtdisi":
                lines.append(f"• {_esc(name)}: yurt dışı erişim kısıtlı (atlandı)")
            else:
                lines.append(f"• {_esc(name)}: geçici hata ({_esc(durum)})")
    if site_url:
        lines.extend(["", f'🔗 <a href="{_esc(site_url)}">Tüm ilanları görüntüle</a>'])
    return "\n".join(lines)[:TELEGRAM_MAX_LEN]


def _format_item_block(item: dict[str, Any]) -> str:
    icon = CATEGORY_ICONS.get(item.get("kategori", ""), "📢")
    kurum = _esc(item.get("kurum") or "Kamu Kurumu")
    baslik = _esc(item.get("baslik") or "")
    kategori = _esc(item.get("kategori") or "Diğer Kamu")
    kaynak = _esc(item.get("kaynak") or "")
    link = _esc(item.get("link") or "")

    meta_parts = [kategori]
    son = _format_date_tr(item.get("sonBasvuru"))
    if son:
        meta_parts.append(f"Son: {son}")
    if item.get("kontenjan"):
        meta_parts.append(f"{item['kontenjan']} kişi")
    if kaynak:
        meta_parts.append(kaynak)

    meta_line = " • ".join(meta_parts)
    if link:
        return f'{icon} <b>{kurum}</b>\n{baslik}\n<i>{meta_line}</i>\n<a href="{link}">İlana git →</a>'
    return f"{icon} <b>{kurum}</b>\n{baslik}\n<i>{meta_line}</i>"


def format_batch_messages(
    yeni_ilanlar: list[dict[str, Any]],
    site_url: str = "",
    max_items_per_msg: int = 5,
    max_messages: int = 3,
) -> list[str]:
    """Batch new announcements into clean HTML messages under Telegram's 4096-char cap."""
    if not yeni_ilanlar:
        return []

    total = len(yeni_ilanlar)
    cap = max_items_per_msg * max_messages
    shown = yeni_ilanlar[:cap]
    overflow = total - len(shown)

    chunks = [shown[i : i + max_items_per_msg] for i in range(0, len(shown), max_items_per_msg)]
    messages: list[str] = []

    for idx, chunk in enumerate(chunks):
        if idx == 0:
            header = f"<b>🆕 {total} Yeni KPSS İlanı</b>" if total > 1 else "<b>🆕 Yeni KPSS İlanı</b>"
        else:
            header = f"<b>Yeni KPSS İlanları ({idx + 1}/{len(chunks)})</b>"

        parts = [header]
        current_len = len(header)
        for item in chunk:
            block = _format_item_block(item)
            # Keep safe margin below 4096 chars.
            if current_len + len(block) + 2 > TELEGRAM_MAX_LEN - 200:
                if parts:
                    messages.append("\n\n".join(parts))
                    parts = ["<b>Yeni KPSS İlanları (devamı)</b>"]
                    current_len = len(parts[0])
            parts.append(block)
            current_len += len(block) + 2

        if idx == len(chunks) - 1:
            footer_lines: list[str] = []
            if overflow > 0:
                footer_lines.append(f"…ve <b>{overflow} yeni ilan daha</b>.")
            if site_url:
                footer_lines.append(f'🔗 <a href="{_esc(site_url)}">Tüm ilanları sitede gör</a>')
            if footer_lines:
                footer = "\n".join(footer_lines)
                if current_len + len(footer) + 2 <= TELEGRAM_MAX_LEN:
                    parts.append(footer)
                else:
                    messages.append("\n\n".join(parts))
                    parts = [footer]

        messages.append("\n\n".join(parts))

    return [m[:TELEGRAM_MAX_LEN] for m in messages if m.strip()]


def send_telegram_message(
    token: str,
    chat_id: str,
    text: str,
    timeout: float = 20.0,
) -> bool:
    """Send an HTML-formatted message via Telegram Bot API."""
    if not token or not chat_id or not text:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text[:TELEGRAM_MAX_LEN],
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return bool(body.get("ok"))
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as err:
        print(f"[telegram] gönderim hatası: {type(err).__name__}: {err}")
        return False


def send_test_message(token: str, chat_id: str, site_url: str = "") -> bool:
    """Send a short test notification to verify bot token and chat ID."""
    lines = [
        "<b>🔔 KPSS İlan Takip — Test Bildirimi</b>",
        "",
        "Telegram bot bağlantısı başarılı. Yeni KPSS ilanları çıktığında burada bildirilecek.",
    ]
    if site_url:
        lines.extend(["", f'🔗 <a href="{_esc(site_url)}">Siteyi aç</a>'])
    return send_telegram_message(token, chat_id, "\n".join(lines))
