"""ntfy.sh push notifier using Python stdlib only (no account or bot required)."""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_NTFY_SERVER = "https://ntfy.sh"


def _ascii_header(text: str, max_len: int = 120) -> str:
    """Transliterate Turkish characters to safe ASCII for HTTP headers."""
    trans = str.maketrans({
        "Ç": "C", "Ğ": "G", "İ": "I", "Ö": "O", "Ş": "S", "Ü": "U",
        "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
        "Â": "A", "Î": "I", "Û": "U", "â": "a", "î": "i", "û": "u",
        "—": "-", "–": "-", "•": "-", "→": "->",
    })
    cleaned = (text or "").translate(trans)
    ascii_only = cleaned.encode("ascii", errors="ignore").decode("ascii")
    return " ".join(ascii_only.split())[:max_len]


def _format_date_tr(iso_date: str | None) -> str:
    if not iso_date or len(iso_date) < 10:
        return ""
    parts = iso_date[:10].split("-")
    if len(parts) != 3:
        return iso_date
    return f"{parts[2]}.{parts[1]}.{parts[0]}"


def format_ntfy_welcome(
    total: int,
    kaynak_ozet: dict[str, Any],
    site_url: str = "",
) -> tuple[str, str]:
    """Format one-time initial summary message for ntfy.sh."""
    title = "KPSS Ilan Takibi Basladi"
    lines = [
        f"İlk taramada {total} güncel ilan kayıt altına alındı.",
        "Bundan sonra yalnızca yeni yayımlanan ilanlar bildirilecek.",
        "",
        "Kaynak Özeti:",
    ]
    for name, info in kaynak_ozet.items():
        if isinstance(info, dict):
            durum = info.get("durum", "ok")
            adet = info.get("adet", 0)
            if durum == "ok":
                lines.append(f"- {name}: {adet} ilan")
            elif durum == "engelli_yurtdisi":
                lines.append(f"- {name}: yurt dışı erişim kısıtlı (atlandı)")
            else:
                lines.append(f"- {name}: geçici hata ({durum})")
    if site_url:
        lines.extend(["", f"Site: {site_url}"])
    return title, "\n".join(lines)


def format_ntfy_messages(
    yeni_ilanlar: list[dict[str, Any]],
    site_url: str = "",
    max_items: int = 5,
) -> list[dict[str, str]]:
    """Format individual ntfy.sh notifications (capped) plus optional overflow summary."""
    if not yeni_ilanlar:
        return []

    messages: list[dict[str, str]] = []
    shown = yeni_ilanlar[:max_items]
    overflow = len(yeni_ilanlar) - len(shown)

    for item in shown:
        kurum = item.get("kurum") or "Kamu Kurumu"
        baslik = item.get("baslik") or ""
        kategori = item.get("kategori") or "Diğer Kamu"
        kaynak = item.get("kaynak") or ""
        link = item.get("link") or site_url or ""

        meta_parts = [kategori]
        son = _format_date_tr(item.get("sonBasvuru"))
        if son:
            meta_parts.append(f"Son: {son}")
        if item.get("kontenjan"):
            meta_parts.append(f"{item['kontenjan']} kişi")
        if kaynak:
            meta_parts.append(kaynak)

        body_lines = [baslik, " • ".join(meta_parts)]
        if link:
            body_lines.append(link)

        messages.append({
            "title": _ascii_header(f"Yeni KPSS Ilani: {kurum}"),
            "body": "\n".join(body_lines),
            "click": link if link and link.isascii() else "",
        })

    if overflow > 0:
        body = f"Ve {overflow} yeni KPSS ilanı daha yayımlandı."
        if site_url:
            body += f"\n{site_url}"
        messages.append({
            "title": _ascii_header(f"+{overflow} yeni KPSS ilani daha"),
            "body": body,
            "click": site_url if site_url and site_url.isascii() else "",
        })

    return messages


def send_ntfy_message(
    topic: str,
    title: str,
    body: str,
    click: str = "",
    server: str = DEFAULT_NTFY_SERVER,
    timeout: float = 20.0,
) -> bool:
    """Publish a UTF-8 notification message to an ntfy topic with ASCII-safe headers."""
    clean_topic = (topic or "").strip().strip("/")
    clean_server = (server or DEFAULT_NTFY_SERVER).strip().rstrip("/")
    if not clean_topic or not body:
        return False

    url = f"{clean_server}/{urllib.parse.quote(clean_topic, safe='-_')}"
    headers: dict[str, str] = {
        "Title": _ascii_header(title) or "KPSS Ilan Takip",
        "Content-Type": "text/plain; charset=utf-8",
    }
    if click and click.isascii() and click.startswith(("http://", "https://")):
        headers["Click"] = click

    req = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as err:
        print(f"[ntfy] gönderim hatası: {type(err).__name__}: {err}")
        return False


def send_ntfy_test(
    topic: str,
    site_url: str = "",
    server: str = DEFAULT_NTFY_SERVER,
) -> bool:
    """Send a short test notification to verify ntfy topic subscription."""
    body = "ntfy.sh bildirim bağlantısı başarılı. Yeni KPSS ilanları çıktığında burada bildirilecek."
    if site_url:
        body += f"\n\nSite: {site_url}"
    return send_ntfy_message(
        topic=topic,
        title="KPSS Ilan Takip - Test Bildirimi",
        body=body,
        click=site_url,
        server=server,
    )
