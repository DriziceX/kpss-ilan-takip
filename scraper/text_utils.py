"""Turkish-aware text cleaning, date parsing, classification, and deduplication helpers."""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import re
from zoneinfo import ZoneInfo

TR_TZ = ZoneInfo("Europe/Istanbul")

_TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı", "Ç": "ç", "Ğ": "ğ", "Ö": "ö", "Ş": "ş", "Ü": "ü"})
_TR_UPPER_MAP = str.maketrans({"i": "İ", "ı": "I", "ç": "Ç", "ğ": "Ğ", "ö": "Ö", "ş": "Ş", "ü": "Ü"})
_ASCII_FOLD_MAP = str.maketrans({
    "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
    "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u",
    "â": "a", "î": "i", "û": "u", "Â": "a", "Î": "i", "Û": "u",
})

MONTHS_TR: dict[str, int] = {
    "ocak": 1, "oca": 1,
    "şubat": 2, "subat": 2, "şub": 2, "sub": 2,
    "mart": 3, "mar": 3,
    "nisan": 4, "nis": 4,
    "mayıs": 5, "mayis": 5, "may": 5,
    "haziran": 6, "haz": 6,
    "temmuz": 7, "tem": 7,
    "ağustos": 8, "agustos": 8, "ağu": 8, "agu": 8,
    "eylül": 9, "eylul": 9, "eyl": 9,
    "ekim": 10, "eki": 10,
    "kasım": 11, "kasim": 11, "kas": 11,
    "aralık": 12, "aralik": 12, "ara": 12,
}

SMALL_WORDS = {"ve", "ile", "veya", "ya", "da", "de", "için", "icin", "göre", "üzere", "uzere"}

KNOWN_ACRONYMS = {
    "kpss", "osym", "tc", "t.c.", "tbmm", "tika", "teias", "euas", "tcdd",
    "tuik", "tubitak", "yok", "meb", "msb", "iskur", "ibb", "dsı", "dsi",
    "ptt", "kgm", "ogm", "afad", "sgk", "gib", "rtuk", "spdk", "spk",
    "bddk", "epdk", "kvkk", "btk", "rekabet", "csb", "çşb", "sbb", "hsb",
    "hsk", "ysk", "jgk", "jsga", "dzkk", "hvkk", "kkk", "sahil", "tsk",
    "a.ş.", "a.s.", "t.a.ş.", "t.a.s.", "k.k.", "d.s.i.", "t.c", "v.b.",
    "4/b", "4-b", "4/a", "657", "399", "tmy", "yds", "ales", "yök", "bb",
    "i̇bb", "gsb", "tarım",
}

_STRICT_ACRONYMS = {
    "kpss": "KPSS",
    "osym": "ÖSYM",
    "ösym": "ÖSYM",
    "t.c.": "T.C.",
    "t.c": "T.C.",
    "tc": "T.C.",
    "tbmm": "TBMM",
    "tika": "TİKA",
    "ti̇ka": "TİKA",
    "teias": "TEİAŞ",
    "teiaş": "TEİAŞ",
    "euas": "EÜAŞ",
    "eüaş": "EÜAŞ",
    "tcdd": "TCDD",
    "tuik": "TÜİK",
    "tüik": "TÜİK",
    "tubitak": "TÜBİTAK",
    "tübitak": "TÜBİTAK",
    "yok": "YÖK",
    "yök": "YÖK",
    "meb": "MEB",
    "msb": "MSB",
    "iskur": "İŞKUR",
    "işkur": "İŞKUR",
    "ibb": "İBB",
    "dsi": "DSİ",
    "dsı": "DSİ",
    "ptt": "PTT",
    "kgm": "KGM",
    "ogm": "OGM",
    "afad": "AFAD",
    "sgk": "SGK",
    "gib": "GİB",
    "rtuk": "RTÜK",
    "rtük": "RTÜK",
    "spk": "SPK",
    "bddk": "BDDK",
    "epdk": "EPDK",
    "kvkk": "KVKK",
    "btk": "BTK",
    "csb": "ÇŞB",
    "çşb": "ÇŞB",
    "sbb": "SBB",
    "hsk": "HSK",
    "ysk": "YSK",
    "jgk": "JGK",
    "jsga": "JSGA",
    "tsk": "TSK",
    "tmy": "TMY",
    "yds": "YDS",
    "ales": "ALES",
    "gsb": "GSB",
    "a.ş.": "A.Ş.",
    "a.s.": "A.Ş.",
    "a.ş": "A.Ş.",
    "4/b": "4/B",
    "4-b": "4/B",
    "4/a": "4/A",
    "bb": "BB",
    "vhki": "VHKİ",
    "tkdk": "TKDK",
    "tkgm": "TKGM",
    "dhmi": "DHMİ",
    "dhmı": "DHMİ",
    "tdk": "TDK",
    "ttk": "TTK",
    "mke": "MKE",
    "botaş": "BOTAŞ",
    "botas": "BOTAŞ",
    "tpao": "TPAO",
    "epiaş": "EPİAŞ",
    "rt": "RT",
    "p94": "P94",
    "p93": "P93",
    "p3": "P3",
    "p1": "P1",
    "p2": "P2",
    "paem": "PAEM",
    "ika": "İKA",
    "it": "IT",
    "ii": "II",
    "iii": "III",
    "iv": "IV",
}

STOPWORDS = {
    "ve", "ile", "veya", "icin", "uzere", "bazi", "kamu", "kurum", "kurulus",
    "kuruluslarinin", "personel", "alimi", "alim", "ilani", "ilan", "duyuru",
    "duyurusu", "giris", "sinav", "sinavi", "ilk", "defa", "atanmak",
    "baskanligi", "baskanligina", "genel", "mudurlugu", "mudurlugune",
    "rektorlugu", "rektorlugune", "bakanligi", "bakanligina", "belediye",
    "belediyesi", "belediyesine", "ili", "il", "istihdam", "edilmek",
    "tasra", "teskilati", "hizmet", "birimlerinde", "t", "c", "tc",
    "sozlesmeli", "4", "b", "2026", "2027", "yili", "sayili",
}


def today_tr() -> dt.date:
    """Return current date in Europe/Istanbul timezone."""
    return dt.datetime.now(TR_TZ).date()


def now_tr_iso() -> str:
    """Return current timestamp in ISO-8601 format (UTC with Z suffix)."""
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def tr_lower(text: str) -> str:
    """Lowercase text with proper Turkish İ/i and I/ı handling."""
    return (text or "").translate(_TR_LOWER_MAP).lower()


def tr_upper(text: str) -> str:
    """Uppercase text with proper Turkish i/İ and ı/I handling."""
    return (text or "").translate(_TR_UPPER_MAP).upper()


def ascii_fold(text: str) -> str:
    """Lowercase and transliterate Turkish characters to ASCII for matching."""
    # Remove combining dot above introduced by lowercasing İ in some inputs.
    cleaned = (text or "").replace("İ", "i").replace("I", "i").replace("\u0307", "")
    return cleaned.translate(_ASCII_FOLD_MAP).lower()


def clean_text(text: str) -> str:
    """Unescape HTML entities, strip tags/comments, and collapse whitespace."""
    if not text:
        return ""
    stripped = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    unescaped = html.unescape(stripped)
    unescaped = unescaped.replace("\xa0", " ").replace("\ufeff", "")
    return re.sub(r"\s+", " ", unescaped).strip()


def _capitalize_token(token: str, is_first: bool) -> str:
    if not token:
        return token

    match = re.match(r"^([(\[\"'“‘]*)(.*?)([)\],.;:!?'\"”’]*)$", token)
    if not match:
        return token
    lead, core, trail = match.groups()
    if not core:
        return token

    low = tr_lower(core).replace("\u0307", "")
    if low in _STRICT_ACRONYMS:
        return f"{lead}{_STRICT_ACRONYMS[low]}{trail}"

    # Handle hyphen/slash compounds recursively (e.g., 4/B, SÖZLEŞMELİ/MEMUR).
    if "/" in core and not core.startswith("http"):
        parts = [_capitalize_token(p, i == 0 and is_first) for i, p in enumerate(core.split("/"))]
        return f"{lead}{'/'.join(parts)}{trail}"
    if "-" in core and len(core) > 2:
        parts = [_capitalize_token(p, is_first) for p in core.split("-")]
        return f"{lead}{'-'.join(parts)}{trail}"

    if not is_first and low in SMALL_WORDS:
        return f"{lead}{low}{trail}"

    # Preserve Turkish suffixes after apostrophe (e.g., TİKA'nın, İŞKUR'a).
    if "'" in core or "’" in core:
        sep = "'" if "'" in core else "’"
        stem, suffix = core.split(sep, 1)
        stem_low = tr_lower(stem).replace("\u0307", "")
        stem_out = _STRICT_ACRONYMS.get(stem_low, tr_upper(stem[:1]) + tr_lower(stem[1:]))
        return f"{lead}{stem_out}{sep}{tr_lower(suffix)}{trail}"

    first_char = tr_upper(low[:1])
    rest = low[1:]
    return f"{lead}{first_char}{rest}{trail}"


def tr_title(text: str) -> str:
    """Convert ALL-CAPS Turkish institutional titles to readable Turkish title case."""
    cleaned = clean_text(text)
    if not cleaned:
        return ""
    # Only transform if the string is predominantly uppercase (to avoid altering mixed-case prose).
    letters = [ch for ch in cleaned if ch.isalpha()]
    if not letters:
        return cleaned
    upper_ratio = sum(1 for ch in letters if ch == tr_upper(ch)) / len(letters)
    if upper_ratio < 0.72:
        return cleaned

    tokens = cleaned.split(" ")
    out: list[str] = []
    for idx, tok in enumerate(tokens):
        is_first = idx == 0 or (out and out[-1].endswith((":", "-", "–", "—")))
        out.append(_capitalize_token(tok, is_first=is_first))
    return " ".join(out)


def parse_tr_date(text: str, ref_date: dt.date | None = None) -> str | None:
    """Parse Turkish full/abbreviated or numeric dates into ISO YYYY-MM-DD."""
    if not text:
        return None
    ref = ref_date or today_tr()
    cleaned = clean_text(text)

    # ISO format: YYYY-MM-DD
    m_iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", cleaned)
    if m_iso:
        try:
            return dt.date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))).isoformat()
        except ValueError:
            pass

    # Numeric format: DD.MM.YYYY or DD/MM/YYYY (with optional HH:MM)
    m_num = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", cleaned)
    if m_num:
        try:
            return dt.date(int(m_num.group(3)), int(m_num.group(2)), int(m_num.group(1))).isoformat()
        except ValueError:
            pass

    # Turkish month name with explicit year (2-digit or 4-digit): "23 Aralık 2026", "23 ARA 26"
    m_full = re.search(r"\b(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{2}|\d{4})\b", cleaned)
    if m_full:
        day = int(m_full.group(1))
        month_key = tr_lower(m_full.group(2)).replace("\u0307", "")
        year = int(m_full.group(3))
        if year < 100:
            year += 2000
        month = MONTHS_TR.get(month_key) or MONTHS_TR.get(ascii_fold(month_key))
        if month:
            try:
                return dt.date(year, month, day).isoformat()
            except ValueError:
                pass

    # Turkish month name without year: "25 Kasım" -> infer nearest date around ref_date
    m_short = re.search(r"\b(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]{3,})\b", cleaned)
    if m_short:
        day = int(m_short.group(1))
        month_key = tr_lower(m_short.group(2)).replace("\u0307", "")
        month = MONTHS_TR.get(month_key) or MONTHS_TR.get(ascii_fold(month_key))
        if month:
            candidates: list[dt.date] = []
            for y in (ref.year - 1, ref.year, ref.year + 1):
                try:
                    candidates.append(dt.date(y, month, day))
                except ValueError:
                    continue
            if candidates:
                best = min(candidates, key=lambda d: abs((d - ref).days))
                return best.isoformat()

    return None


def make_id(key: str) -> str:
    """Return a deterministic 12-char SHA-1 hex identifier."""
    return hashlib.sha1((key or "").encode("utf-8")).hexdigest()[:12]


def normalize_tokens(text: str, drop_stopwords: bool = True) -> set[str]:
    """Extract normalized ASCII-folded alphanumeric tokens for matching."""
    folded = ascii_fold(clean_text(text))
    raw_tokens = re.findall(r"[a-z0-9]+", folded)
    out = set()
    for tok in raw_tokens:
        if len(tok) < 2 and not tok.isdigit():
            continue
        if drop_stopwords and tok in STOPWORDS:
            continue
        out.add(tok)
    return out


def fingerprint(kurum: str, baslik: str) -> str:
    """Create a canonical alphanumeric fingerprint for institution + title."""
    k = " ".join(sorted(normalize_tokens(kurum, drop_stopwords=True)))
    b = " ".join(sorted(normalize_tokens(baslik, drop_stopwords=True)))
    return f"{k}|{b}"


def classify_category(kurum: str, baslik: str, raw_cat: str = "") -> str:
    """Classify an announcement into one of the standard app categories."""
    folded = ascii_fold(f"{raw_cat} {kurum} {baslik}")

    if any(k in folded for k in ("merkezi yerlestirme", "osym", "tercih", "kpss-20", "kpss 20")):
        return "Merkezi (ÖSYM)"
    if any(k in folded for k in ("belediye", "zabita", "itfaiye", "buyuksehir", "mahalli", "kariyer ibb")):
        return "Belediye"
    if any(k in folded for k in ("askeri", "subay", "astsubay", "uzman erbas", "jandarma", "sahil guvenlik", "polis", "bekci", "pomem", "pmyo", "paem")):
        return "Askeri / Güvenlik"
    if any(k in folded for k in ("surekli isci", "gecici isci", "engelli isci", "eski hukumlu isci", "tmy isci", "iskur", "isci alim", "isci ilan")):
        return "İşçi / İŞKUR"
    if any(k in folded for k in ("sozlesmeli", "4/b", "4-b", "bilisim personeli")):
        return "Sözleşmeli (4/B)"
    if any(k in folded for k in (
        "a grubu", "b grubu", "kariyer meslek", "uzman yardimci",
        "mufettis yardimci", "denetci yardimci", "kaymakam", "hakim",
        "memur alim", "memur ilan", "yaris", "giris sinav",
    )):
        return "Memur (A/B Grubu)"
    return "Diğer Kamu"


def extract_tags(baslik: str, raw_cat: str = "") -> tuple[list[str], list[str]]:
    """Extract education levels and KPSS score types only when explicitly mentioned."""
    folded = ascii_fold(f"{raw_cat} {baslik}")
    egitim: list[str] = []
    puan: list[str] = []

    if re.search(r"\b(ortaogretim|lise)\b", folded):
        egitim.append("Ortaöğretim")
    if re.search(r"\b(on\s*lisans|onlisans)\b", folded):
        egitim.append("Önlisans")
    if re.search(r"\blisans\b", folded) and not re.search(r"\bon\s*lisans\b", folded):
        egitim.append("Lisans")
    elif re.search(r"(?<!on)\s\blisans\b", folded):
        egitim.append("Lisans")

    for code in ("P94", "P93", "P3", "P1", "P2"):
        if re.search(rf"\b{code.lower()}\b", folded) or re.search(rf"\bkpssp\s*\(?{code[1:]}\)?\b", folded):
            puan.append(code)

    return egitim, puan


def extract_quota(text: str) -> int | None:
    """Extract recruitment headcount when explicitly stated, ignoring laws/years/ages."""
    if not text:
        return None
    cleaned = clean_text(text)

    # Direct "N kişi" pattern (e.g. "2 kişi", "8.939 kişi").
    m_kisi = re.search(r"\b(\d{1,3}(?:\.\d{3})*|\d{1,5})\s*kişi\b", tr_lower(cleaned))
    if m_kisi:
        val = int(m_kisi.group(1).replace(".", ""))
        if 0 < val <= 50000:
            return val

    low = tr_lower(cleaned)
    marker = re.search(
        r"(alacak|alınacak|alınacaktır|alim|alım|istihdam|temin|sözleşmeli|sürekli işçi|geçici işçi|işçi|memur|personel|uzman|mühendis|zabıta|itfaiye)",
        low,
    )
    prefix = low[: marker.end()] if marker else low
    last_candidate: int | None = None
    for m in re.finditer(
        r"\b(\d{1,3}(?:\.\d{3})+|\d{1,5})\b(?!\s*(?:sayılı|sayili|yaş|yas|yıl|yil|gün|gun|madde|fıkra|fikra|nolu|no\.?lu|bin|kat|dönem|donem|ncı|nci|uncu|üncü|inci|ıncı|\.))",
        prefix,
    ):
        raw_num = m.group(1)
        val = int(raw_num.replace(".", ""))
        # Skip likely years and slash/hyphen references like 4/B or 2026-1.
        if 1900 <= val <= 2100:
            continue
        if m.start() > 0 and prefix[m.start() - 1] in "/-":
            continue
        if m.end() < len(prefix) and prefix[m.end()] in "/-":
            continue
        if 1 <= val <= 50000:
            last_candidate = val
    return last_candidate
