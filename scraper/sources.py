"""Scrapers and merger for verified official and structured Turkish KPSS sources."""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import re
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any

from scraper.http_client import fetch_bytes, fetch_text, polite_pause
from scraper.text_utils import (
    TR_TZ,
    ascii_fold,
    classify_category,
    clean_text,
    extract_quota,
    extract_tags,
    make_id,
    normalize_tokens,
    parse_tr_date,
    today_tr,
    tr_lower,
    tr_title,
)

KARIYER_KAPISI_RSS = "https://kariyerkapisi.gov.tr/rss"
CSB_BASE = "https://yerelyonetimler.csb.gov.tr/duyurular"
OSYM_HOME = "https://www.osym.gov.tr/SinavGrubu/Index/3"
KADRO_ATLASI_URL = "https://kadroatlasi.com.tr/ilan"
KAMUILAN_SBB_URL = "https://kamuilan.sbb.gov.tr/"

CSB_INCLUDE_RE = re.compile(
    r"(alım|alim|memur|zabıta|zabita|itfaiye|personel|sınav|sinav|kadro)",
    re.I,
)
CSB_EXCLUDE_RE = re.compile(
    r"(rehber|pusula|formlar|şube müdürlüğü isimleri|sube mudurlugu isimleri|eğitim programı|egitim programi|duyuru değildir)",
    re.I,
)

KADRO_SOURCE_MAP = {
    "resmi-gazete": "Resmî Gazete",
    "kariyer-kapisi": "Kariyer Kapısı",
    "iskur": "İŞKUR",
    "kariyer-ibb": "İBB Kariyer",
    "konya-bb": "Konya BB",
}


def _strip_repeated_prefix(kurum: str, baslik: str) -> str:
    """Strip duplicate institution prefix from Kariyer Kapısı RSS titles."""
    k_fold = ascii_fold(kurum).strip()
    b_clean = baslik.strip()
    for sep in (" - ", " – ", " — ", ": "):
        if sep in b_clean:
            first, rest = b_clean.split(sep, 1)
            if ascii_fold(first).strip() == k_fold and rest.strip():
                return rest.strip()
    return b_clean


def parse_kariyer_kapisi_rss(xml_text: str, ref_date: dt.date | None = None) -> list[dict[str, Any]]:
    """Parse official Kariyer Kapısı RSS XML feed into normalized listing records."""
    cleaned_xml = xml_text.lstrip("\ufeff").strip()
    root = ET.fromstring(cleaned_xml)
    today = ref_date or today_tr()
    out: list[dict[str, Any]] = []
    seen_links: set[str] = set()

    for item in root.findall(".//item"):
        link = clean_text(item.findtext("link") or item.findtext("guid") or "")
        raw_title = clean_text(item.findtext("title") or "")
        raw_cat = clean_text(item.findtext("category") or "")
        pub_raw = clean_text(item.findtext("pubDate") or "")

        if not link or not raw_title or link in seen_links:
            continue
        if "yurt dışı eğitim" in tr_lower(raw_cat) and "kpss" not in tr_lower(raw_title):
            continue

        seen_links.add(link)
        if " - " in raw_title:
            kurum_raw, baslik_raw = raw_title.split(" - ", 1)
            baslik_raw = _strip_repeated_prefix(kurum_raw, baslik_raw)
        else:
            kurum_raw = "Kamu Kurumu"
            baslik_raw = raw_title

        kurum = tr_title(kurum_raw)
        baslik = tr_title(baslik_raw)

        yayin_tarihi = today.isoformat()
        if pub_raw:
            try:
                parsed_dt = email.utils.parsedate_to_datetime(pub_raw)
                if parsed_dt.tzinfo is not None:
                    yayin_tarihi = parsed_dt.astimezone(TR_TZ).date().isoformat()
                else:
                    yayin_tarihi = parsed_dt.date().isoformat()
            except (TypeError, ValueError):
                yayin_tarihi = parse_tr_date(pub_raw, ref_date=today) or today.isoformat()

        egitim, puan = extract_tags(baslik, raw_cat)
        out.append({
            "id": make_id(f"kk|{link}"),
            "kurum": kurum,
            "baslik": baslik,
            "kategori": classify_category(kurum, baslik, raw_cat),
            "kaynak": "Kariyer Kapısı",
            "resmi": True,
            "toplayici": None,
            "yayinTarihi": yayin_tarihi,
            "sonBasvuru": None,
            "kontenjan": extract_quota(baslik),
            "durum": "acik",
            "link": link,
            "ozetLink": None,
            "egitim": egitim,
            "puanTurleri": puan,
            "ilkGorulme": None,
        })
    return out


def fetch_kariyer_kapisi() -> list[dict[str, Any]]:
    """Fetch and parse official Kariyer Kapısı RSS feed."""
    raw = fetch_bytes(
        KARIYER_KAPISI_RSS,
        headers={"Accept": "application/rss+xml, application/xml, text/xml, */*"},
    )
    xml_text = raw.decode("utf-8-sig", errors="replace")
    return parse_kariyer_kapisi_rss(xml_text)


def _split_municipal_title(raw_title: str) -> tuple[str, str]:
    """Extract municipality institution name and clean title from ÇŞB announcements."""
    cleaned = clean_text(raw_title).rstrip(".").strip()
    match = re.match(
        r"^(.+?(?:BELEDİYE\s+BAŞKANLIĞINA|BELEDİYESİNE|BELEDİYESİ\s+BAŞKANLIĞINA|SU\s+VE\s+KANALİZASYON\s+İDARESİNE|İDARESİ\s+GENEL\s+MÜDÜRLÜĞÜNE))\s+(.+)$",
        cleaned,
        flags=re.I,
    )
    if match:
        kurum_raw = match.group(1).strip()
        # Trim trailing Turkish dative suffix (-na / -ne) for cleaner display.
        kurum_raw = re.sub(r"BAŞKANLIĞINA$", "BAŞKANLIĞI", kurum_raw, flags=re.I)
        kurum_raw = re.sub(r"BELEDİYESİNE$", "BELEDİYESİ", kurum_raw, flags=re.I)
        kurum_raw = re.sub(r"MÜDÜRLÜĞÜNE$", "MÜDÜRLÜĞÜ", kurum_raw, flags=re.I)
        kurum_raw = re.sub(r"İDARESİNE$", "İDARESİ", kurum_raw, flags=re.I)
        baslik_raw = match.group(2).strip()
        return tr_title(kurum_raw), tr_title(baslik_raw)
    return "Belediye / Yerel Yönetim", tr_title(cleaned)


def parse_csb_yerel_html(
    page_html: str,
    ref_date: dt.date | None = None,
    max_age_days: int = 45,
) -> list[dict[str, Any]]:
    """Parse official ÇŞB Yerel Yönetimler announcement cards."""
    today = ref_date or today_tr()
    out: list[dict[str, Any]] = []
    seen_links: set[str] = set()

    for match in re.finditer(
        r'<a[^>]+href=["\']([^"\']+)["\'][^>]*class=["\'][^"\']*duyurular-wrapper[^"\']*["\'][^>]*>(.*?)</a>',
        page_html,
        flags=re.S | re.I,
    ):
        href = html.unescape(match.group(1)).strip()
        inner = match.group(2)
        if not href or href in seen_links:
            continue
        abs_url = urllib.parse.urljoin(CSB_BASE, href)

        date_m = re.search(r'<div[^>]*class=["\'][^"\']*\bdate\b[^"\']*["\'][^>]*>(.*?)</div>', inner, flags=re.S | re.I)
        info_m = re.search(r'<div[^>]*class=["\'][^"\']*\binfo\b[^"\']*["\'][^>]*>(.*?)</div>', inner, flags=re.S | re.I)
        raw_date = clean_text(date_m.group(1)) if date_m else ""
        raw_title = clean_text(info_m.group(1)) if info_m else clean_text(inner)

        if not raw_title or len(raw_title) < 12:
            continue
        if CSB_EXCLUDE_RE.search(raw_title):
            continue
        if not CSB_INCLUDE_RE.search(raw_title):
            continue

        yayin_iso = parse_tr_date(raw_date, ref_date=today)
        if yayin_iso:
            try:
                yayin_dt = dt.date.fromisoformat(yayin_iso)
                if (today - yayin_dt).days > max_age_days:
                    continue
            except ValueError:
                pass
        else:
            yayin_iso = today.isoformat()

        seen_links.add(href)
        kurum, baslik = _split_municipal_title(raw_title)
        egitim, puan = extract_tags(baslik)
        out.append({
            "id": make_id(f"csb|{abs_url}"),
            "kurum": kurum,
            "baslik": baslik,
            "kategori": "Belediye",
            "kaynak": "Yerel Yönetimler (ÇŞB)",
            "resmi": True,
            "toplayici": None,
            "yayinTarihi": yayin_iso,
            "sonBasvuru": None,
            "kontenjan": extract_quota(raw_title),
            "durum": "acik",
            "link": abs_url,
            "ozetLink": None,
            "egitim": egitim,
            "puanTurleri": puan,
            "ilkGorulme": None,
        })
    return out


def fetch_csb_yerel(pages: int = 3) -> list[dict[str, Any]]:
    """Fetch first N pages of ÇŞB Yerel Yönetimler recruitment announcements."""
    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for page in range(1, max(1, pages) + 1):
        url = CSB_BASE if page == 1 else f"{CSB_BASE}/{page}"
        if page > 1:
            polite_pause(0.5)
        page_html = fetch_text(url, encoding="utf-8")
        for rec in parse_csb_yerel_html(page_html):
            if rec["id"] not in seen_ids:
                seen_ids.add(rec["id"])
                results.append(rec)
    return results


def parse_osym_html(
    page_html: str,
    ref_date: dt.date | None = None,
    max_age_days: int = 45,
) -> list[dict[str, Any]]:
    """Extract recent KPSS announcements from ÖSYM SinavGrubu/Index/3 page."""
    today = ref_date or today_tr()
    out: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for match in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page_html, flags=re.S | re.I):
        href = html.unescape(match.group(1)).strip()
        txt = clean_text(match.group(2))
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        if len(txt) < 18 or "kpss" not in ascii_fold(txt):
            continue
        abs_url = urllib.parse.urljoin("https://www.osym.gov.tr/", href)
        path_lower = urllib.parse.urlparse(abs_url).path.lower()
        if path_lower.endswith(".pdf") or "/sinavgrubu/" in path_lower:
            continue

        yayin_iso = today.isoformat()
        date_prefix = re.match(r"^(\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+\d{4})\s+(.+)$", txt)
        if date_prefix:
            parsed_date = parse_tr_date(date_prefix.group(1), ref_date=today)
            if parsed_date:
                yayin_iso = parsed_date
                try:
                    if (today - dt.date.fromisoformat(parsed_date)).days > max_age_days:
                        continue
                except ValueError:
                    pass
            txt = date_prefix.group(2).strip()

        txt_fold = ascii_fold(txt)
        if any(skip in txt_fold for skip in ("soru kitapcigi", "soru kitapciklari", "cevap kagitlari", "cevap anahtari", "nufus mudurlukleri", "sinava giris belgeleri")):
            continue
        if abs_url in seen_urls:
            continue
        seen_urls.add(abs_url)

        egitim, puan = extract_tags(txt)
        out.append({
            "id": make_id(f"osym|{abs_url}"),
            "kurum": "ÖSYM",
            "baslik": txt,
            "kategori": "Merkezi (ÖSYM)",
            "kaynak": "ÖSYM",
            "resmi": True,
            "toplayici": None,
            "yayinTarihi": yayin_iso,
            "sonBasvuru": None,
            "kontenjan": extract_quota(txt),
            "durum": "acik",
            "link": abs_url,
            "ozetLink": None,
            "egitim": egitim,
            "puanTurleri": puan,
            "ilkGorulme": None,
        })
    return out


def fetch_osym() -> list[dict[str, Any]]:
    """Fetch ÖSYM homepage and extract current KPSS announcements."""
    page_html = fetch_text(OSYM_HOME, encoding="utf-8")
    return parse_osym_html(page_html)


def parse_kadro_atlasi_html(page_html: str, ref_date: dt.date | None = None) -> list[dict[str, Any]]:
    """Parse structured open KPSS/public recruitment cards from Kadro Atlası."""
    today = ref_date or today_tr()
    out: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for match in re.finditer(r'<li[^>]*class=["\'][^"\']*\bkk-ilan\b[^"\']*["\']([^>]*)>(.*?)</li>', page_html, flags=re.S | re.I):
        attrs = match.group(1)
        body = match.group(2)

        durum_m = re.search(r'data-durum=["\']([^"\']*)["\']', attrs, re.I)
        tur_m = re.search(r'data-tur=["\']([^"\']*)["\']', attrs, re.I)
        kaynak_m = re.search(r'data-kaynak=["\']([^"\']*)["\']', attrs, re.I)
        q_m = re.search(r'data-q=["\']([^"\']*)["\']', attrs, re.I)

        durum = (durum_m.group(1) if durum_m else "").strip().lower()
        if durum not in ("acik", "son-gunler", "yakinda"):
            continue

        tur = clean_text(tur_m.group(1)) if tur_m else ""
        kaynak_slug = (kaynak_m.group(1) if kaynak_m else "").strip().lower()
        data_q = clean_text(q_m.group(1)) if q_m else ""

        title_m = re.search(
            r'<h2[^>]*class=["\'][^"\']*kk-ilan__title[^"\']*["\'][^>]*>\s*<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
            body,
            flags=re.S | re.I,
        )
        if not title_m:
            continue

        href = html.unescape(title_m.group(1)).strip()
        abs_url = urllib.parse.urljoin(KADRO_ATLASI_URL, href)
        if abs_url in seen_urls:
            continue
        baslik = clean_text(title_m.group(2))
        if not baslik:
            continue

        # Skip university academic postings unless KPSS is explicitly referenced.
        if ascii_fold(tur) == "akademik personel" and "kpss" not in ascii_fold(f"{baslik} {data_q}"):
            continue

        seen_urls.add(abs_url)
        kurum_m = re.search(r'<p[^>]*class=["\'][^"\']*kk-ilan__kurum[^"\']*["\'][^>]*>(.*?)</p>', body, flags=re.S | re.I)
        kurum = tr_title(clean_text(kurum_m.group(1))) if kurum_m else "Kamu Kurumu"

        yayin_m = re.search(r'aria-label=["\']Yayım tarihi:\s*([^"\']+)["\']', body, flags=re.I)
        yayin_iso = parse_tr_date(yayin_m.group(1), ref_date=today) if yayin_m else None

        son_m = re.search(r'Son başvuru:\s*<strong[^>]*>([^<]+)</strong>', body, flags=re.S | re.I)
        son_iso = parse_tr_date(son_m.group(1), ref_date=today) if son_m else None

        quota_m = re.search(r'<span>\s*([\d.]+)(?:<!--.*?-->)?\s*kişi\s*</span>', body, flags=re.S | re.I)
        kontenjan: int | None = None
        if quota_m:
            try:
                kontenjan = int(quota_m.group(1).replace(".", ""))
            except ValueError:
                kontenjan = None
        if kontenjan is None:
            kontenjan = extract_quota(baslik)

        kaynak_label = KADRO_SOURCE_MAP.get(kaynak_slug, "Resmî Kaynak Derlemesi")
        egitim, puan = extract_tags(f"{baslik} {data_q}", tur)
        out.append({
            "id": make_id(f"ka|{abs_url}"),
            "kurum": kurum,
            "baslik": baslik,
            "kategori": classify_category(kurum, baslik, tur),
            "kaynak": kaynak_label,
            "resmi": False,
            "toplayici": "Kadro Atlası",
            "yayinTarihi": yayin_iso or today.isoformat(),
            "sonBasvuru": son_iso,
            "kontenjan": kontenjan,
            "durum": durum,
            "link": abs_url,
            "ozetLink": abs_url,
            "egitim": egitim,
            "puanTurleri": puan,
            "ilkGorulme": None,
        })
    return out


def fetch_kadro_atlasi() -> list[dict[str, Any]]:
    """Fetch and parse Kadro Atlası listing directory."""
    page_html = fetch_text(KADRO_ATLASI_URL, encoding="utf-8", timeout=25.0)
    return parse_kadro_atlasi_html(page_html)


def parse_kamuilan_sbb_html(page_html: str, ref_date: dt.date | None = None) -> list[dict[str, Any]]:
    """Parse kamuilan.sbb.gov.tr HTML when reachable from a Turkish IP."""
    today = ref_date or today_tr()
    out: list[dict[str, Any]] = []
    seen_links: set[str] = set()

    for li_m in re.finditer(r"<li\b[^>]*>(.*?)</li>", page_html, flags=re.S | re.I):
        block = li_m.group(1)
        if "class='xx'" not in block and 'class="xx"' not in block:
            continue
        day_m = re.search(r"<h4[^>]*>\s*(\d{1,2})\s*</h4>", block, flags=re.S | re.I)
        month_m = re.search(r"<h3[^>]*>\s*([^<]{3,20})\s*</h3>", block, flags=re.S | re.I)
        yayin_iso = today.isoformat()
        if day_m and month_m:
            yayin_iso = parse_tr_date(f"{day_m.group(1)} {month_m.group(2)}", ref_date=today) or yayin_iso

        for a_m in re.finditer(
            r'<a[^>]+href=["\']([^"\']+)["\'][^>]*class=["\'][^"\']*\bxx\b[^"\']*["\'][^>]*>(.*?)</a>',
            block,
            flags=re.S | re.I,
        ):
            href = urllib.parse.urljoin(KAMUILAN_SBB_URL, html.unescape(a_m.group(1)).strip())
            if href in seen_links:
                continue
            inner = a_m.group(2)
            p1_m = re.search(r'class=["\']alt_p1["\'][^>]*>(.*?)</p>', inner, flags=re.S | re.I)
            p2_m = re.search(r'class=["\']alt_p2["\'][^>]*>(.*?)</p>', inner, flags=re.S | re.I)
            if not p1_m or not p2_m:
                continue

            kurum = tr_title(clean_text(p1_m.group(1)))
            p2_raw = p2_m.group(1)
            em_m = re.search(r"<em[^>]*>(.*?)</em>", p2_raw, flags=re.S | re.I)
            son_iso: str | None = None
            if em_m:
                date_range = clean_text(em_m.group(1))
                parts = re.split(r"[-–—]", date_range)
                if parts:
                    son_iso = parse_tr_date(parts[-1], ref_date=dt.date.fromisoformat(yayin_iso))
                p2_raw = p2_raw[: em_m.start()] + " " + p2_raw[em_m.end():]
            baslik = tr_title(clean_text(p2_raw))
            if not baslik:
                continue

            seen_links.add(href)
            egitim, puan = extract_tags(baslik)
            out.append({
                "id": make_id(f"sbb|{href}"),
                "kurum": kurum,
                "baslik": baslik,
                "kategori": classify_category(kurum, baslik),
                "kaynak": "Kamu İlan (SBB)",
                "resmi": True,
                "toplayici": None,
                "yayinTarihi": yayin_iso,
                "sonBasvuru": son_iso,
                "kontenjan": extract_quota(baslik),
                "durum": "acik",
                "link": href,
                "ozetLink": None,
                "egitim": egitim,
                "puanTurleri": puan,
                "ilkGorulme": None,
            })
    return out


def fetch_kamuilan_sbb() -> tuple[list[dict[str, Any]], str]:
    """Optionally fetch kamuilan.sbb.gov.tr (gracefully skipped on HTTP 403)."""
    try:
        page_html = fetch_text(KAMUILAN_SBB_URL, encoding="utf-8", timeout=10.0, retries=1)
        items = parse_kamuilan_sbb_html(page_html)
        return items, "ok"
    except urllib.error.HTTPError as err:
        if err.code == 403:
            return [], "engelli_yurtdisi"
        return [], f"hata_http_{err.code}"
    except Exception:
        return [], "erisilemedi"


def _token_overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / min(len(a), len(b))


def _same_institution(k1: str, k2: str) -> bool:
    t1 = normalize_tokens(k1, drop_stopwords=True)
    t2 = normalize_tokens(k2, drop_stopwords=True)
    if not t1 or not t2:
        return False
    return _token_overlap(t1, t2) >= 0.6


def _is_match(official: dict[str, Any], other: dict[str, Any]) -> bool:
    t_off = normalize_tokens(official["baslik"], drop_stopwords=True)
    t_oth = normalize_tokens(other["baslik"], drop_stopwords=True)
    if t_off and t_off == t_oth and _same_institution(official["kurum"], other["kurum"]):
        return True
    if _same_institution(official["kurum"], other["kurum"]):
        if _token_overlap(t_off, t_oth) >= 0.55:
            return True
    # Exact normalized full title match (for ÖSYM or unique national notices)
    full_off = normalize_tokens(f"{official['kurum']} {official['baslik']}", drop_stopwords=False)
    full_oth = normalize_tokens(f"{other['kurum']} {other['baslik']}", drop_stopwords=False)
    return bool(full_off and full_off == full_oth)


def _enrich_record(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Enrich an official listing using metadata from a secondary structured record."""
    if not target.get("sonBasvuru") and source.get("sonBasvuru"):
        target["sonBasvuru"] = source["sonBasvuru"]
    if target.get("kontenjan") is None and source.get("kontenjan") is not None:
        target["kontenjan"] = source["kontenjan"]
    if not target.get("ozetLink") and source.get("ozetLink"):
        target["ozetLink"] = source["ozetLink"]
    if source.get("durum") == "yakinda" and target.get("durum") == "acik":
        target["durum"] = "yakinda"
    for field in ("egitim", "puanTurleri"):
        existing = list(target.get(field) or [])
        for tag in source.get(field) or []:
            if tag not in existing:
                existing.append(tag)
        target[field] = existing


def merge_listings(
    official_lists: list[list[dict[str, Any]]],
    aggregator_items: list[dict[str, Any]],
    previous_items: list[dict[str, Any]] | None = None,
    ref_date: dt.date | None = None,
) -> list[dict[str, Any]]:
    """Deduplicate, enrich official entries with aggregator metadata, and filter expired items."""
    today = ref_date or today_tr()
    prev_by_id = {item["id"]: item for item in (previous_items or []) if "id" in item}
    prev_by_link = {item["link"]: item for item in (previous_items or []) if "link" in item}

    merged: list[dict[str, Any]] = []
    seen_links: set[str] = set()

    for lst in official_lists:
        for item in lst:
            link = item.get("link", "")
            if not link or link in seen_links:
                continue
            copy = dict(item)
            # Deduplicate across official portals when same institution + title appear.
            dup = next((m for m in merged if _is_match(m, copy)), None)
            if dup is not None:
                _enrich_record(dup, copy)
                continue
            seen_links.add(link)
            merged.append(copy)

    for agg in aggregator_items:
        agg_copy = dict(agg)
        match = next((m for m in merged if m.get("resmi") and _is_match(m, agg_copy)), None)
        if match is not None:
            _enrich_record(match, agg_copy)
            continue
        if agg_copy["link"] in seen_links:
            continue
        # Also deduplicate inside aggregator list itself if near-identical
        dup_agg = next((m for m in merged if not m.get("resmi") and _is_match(m, agg_copy)), None)
        if dup_agg is not None:
            _enrich_record(dup_agg, agg_copy)
            continue
        seen_links.add(agg_copy["link"])
        merged.append(agg_copy)

    final_items: list[dict[str, Any]] = []
    for item in merged:
        son = item.get("sonBasvuru")
        if son:
            try:
                son_dt = dt.date.fromisoformat(son)
                if son_dt < today:
                    continue
                delta = (son_dt - today).days
                if delta <= 3:
                    item["durum"] = "son-gunler"
                elif item.get("durum") != "yakinda":
                    item["durum"] = "acik"
            except ValueError:
                pass

        prev = prev_by_id.get(item["id"]) or prev_by_link.get(item["link"])
        if prev:
            item["ilkGorulme"] = prev.get("ilkGorulme") or today.isoformat()
            # Keep ÖSYM's first-seen publication date so it doesn't drift to today every run.
            if item.get("kaynak") == "ÖSYM" and prev.get("yayinTarihi"):
                item["yayinTarihi"] = prev["yayinTarihi"]
        else:
            item["ilkGorulme"] = today.isoformat()

        final_items.append(item)

    final_items.sort(key=lambda x: x.get("sonBasvuru") or "9999-12-31")
    final_items.sort(key=lambda x: x.get("yayinTarihi") or "", reverse=True)
    return final_items
