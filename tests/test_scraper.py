"""Unit tests for KPSS announcement parsers, Turkish text utils, merger, and Telegram notifier."""

from __future__ import annotations

import datetime as dt
import unittest

from scraper.ntfy_notifier import format_ntfy_messages, format_ntfy_welcome
from scraper.sources import (
    merge_listings,
    parse_csb_yerel_html,
    parse_kadro_atlasi_html,
    parse_kariyer_kapisi_rss,
    parse_osym_html,
)
from scraper.telegram_notifier import (
    TELEGRAM_MAX_LEN,
    filter_for_telegram,
    format_batch_messages,
    format_welcome_message,
)
from scraper.text_utils import (
    classify_category,
    extract_quota,
    extract_tags,
    parse_tr_date,
    tr_lower,
    tr_title,
)


class TextUtilsTests(unittest.TestCase):
    def test_tr_lower_preserves_turkish_i(self) -> None:
        self.assertEqual(tr_lower("İSTANBUL VE IĞDIR"), "istanbul ve ığdır")

    def test_tr_title_handles_acronyms_and_suffixes(self) -> None:
        self.assertEqual(
            tr_title("TEKİRDAĞ BÜYÜKŞEHİR BELEDİYE BAŞKANLIĞINA"),
            "Tekirdağ Büyükşehir Belediye Başkanlığına",
        )
        self.assertEqual(
            tr_title("KPSS-2026/2 ÖSYM VE TÜİK 4/B SÖZLEŞMELİ PERSONEL"),
            "KPSS-2026/2 ÖSYM ve TÜİK 4/B Sözleşmeli Personel",
        )

    def test_parse_tr_date_variants(self) -> None:
        ref = dt.date(2026, 12, 23)
        self.assertEqual(parse_tr_date("23 Aralık 2026", ref), "2026-12-23")
        self.assertEqual(parse_tr_date("23 ARA 26", ref), "2026-12-23")
        self.assertEqual(parse_tr_date("06 OCA 2027", ref), "2027-01-06")
        self.assertEqual(parse_tr_date("28.12.2026 18:00", ref), "2026-12-28")
        self.assertEqual(parse_tr_date("15 ŞUB 2027", ref), "2027-02-15")
        self.assertEqual(parse_tr_date("25 Kasım", ref), "2026-11-25")

    def test_extract_quota_skips_laws_years_and_ages(self) -> None:
        self.assertEqual(extract_quota("20 Kültür ve Turizm Uzman Yardımcılığı"), 20)
        self.assertEqual(extract_quota("8.939 Sürekli İşçi Alım İlanı"), 8939)
        self.assertEqual(extract_quota("657 sayılı Kanun kapsamında 2 kişi alınacak"), 2)
        self.assertIsNone(extract_quota("2026-1 Sözleşmeli (4/B) Personel Alım İlanı"))
        self.assertIsNone(extract_quota("35 yaşını doldurmamış adaylar için memur alımı"))

    def test_classify_category(self) -> None:
        self.assertEqual(classify_category("ÖSYM", "KPSS-2026/2 Tercih Kılavuzu"), "Merkezi (ÖSYM)")
        self.assertEqual(classify_category("Kadıköy Belediyesi", "Zabıta Memuru Alımı"), "Belediye")
        self.assertEqual(classify_category("Sağlık Bakanlığı", "8.939 Sürekli İşçi", "Sürekli İşçi"), "İşçi / İŞKUR")
        self.assertEqual(classify_category("Gazi Üniversitesi", "4/B Sözleşmeli Personel"), "Sözleşmeli (4/B)")
        self.assertEqual(classify_category("Rekabet Kurumu", "Uzman Yardımcılığı Giriş Sınavı", "A Grubu Memur"), "Memur (A/B Grubu)")

    def test_extract_tags_only_when_explicit(self) -> None:
        egitim, puan = extract_tags("Ortaöğretim (P94) ve Ön Lisans (P93) Memur Alımı")
        self.assertEqual(egitim, ["Ortaöğretim", "Önlisans"])
        self.assertEqual(puan, ["P94", "P93"])
        self.assertEqual(extract_tags("Sözleşmeli Personel Alım İlanı"), ([], []))


class SourceParserTests(unittest.TestCase):
    def test_parse_kariyer_kapisi_rss_with_bom_and_duplicate_prefix(self) -> None:
        sample_xml = """\ufeff<?xml version="1.0" encoding="utf-8"?>
        <rss version="2.0"><channel>
          <item>
            <guid>https://kariyerkapisi.gov.tr/IlanDetay?i=111</guid>
            <link>https://kariyerkapisi.gov.tr/IlanDetay?i=111</link>
            <category>Merkezi Yerleştirme (ÖSYM)</category>
            <title>ELEKTRİK ÜRETİM A.Ş. - ELEKTRİK ÜRETİM A.Ş. - SÖZLEŞMELİ PERSONEL ALIMI</title>
            <pubDate>Thu, 17 Dec 2026 17:10:00 +0300</pubDate>
          </item>
          <item>
            <guid>https://kariyerkapisi.gov.tr/IlanDetay?i=222</guid>
            <link>https://kariyerkapisi.gov.tr/IlanDetay?i=222</link>
            <category>Yurt Dışı Eğitim İlanları</category>
            <title>MEB - YURT DIŞI BURS DUYURUSU</title>
            <pubDate>Thu, 17 Dec 2026 17:10:00 +0300</pubDate>
          </item>
        </channel></rss>"""
        items = parse_kariyer_kapisi_rss(sample_xml, ref_date=dt.date(2026, 12, 23))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["kaynak"], "Kariyer Kapısı")
        self.assertTrue(items[0]["resmi"])
        self.assertEqual(items[0]["yayinTarihi"], "2026-12-17")
        self.assertEqual(items[0]["baslik"], "Sözleşmeli Personel Alımı")

    def test_parse_csb_yerel_filters_guides_and_splits_municipality(self) -> None:
        sample_html = """
        <a href="https://yerelyonetimler.csb.gov.tr/rehber-111" class="duyurular-wrapper">
          <div class="date"><span><i>23</i> Aralık 2026</span><p>Çarşamba</p></div>
          <div class="info"><p>Personel Hizmetleri Rehberleri</p></div>
        </a>
        <a href="https://yerelyonetimler.csb.gov.tr/tekirdag-duyuru-480010" class="duyurular-wrapper">
          <div class="date"><span><i>23</i> Aralık 2026</span><p>Çarşamba</p></div>
          <div class="info"><p>TEKİRDAĞ BÜYÜKŞEHİR BELEDİYE BAŞKANLIĞINA İLK DEFA ATANMAK ÜZERE MEMUR ALIM İLANI...</p></div>
        </a>
        <a href="https://yerelyonetimler.csb.gov.tr/eski-duyuru-1" class="duyurular-wrapper">
          <div class="date"><span><i>01</i> Eylül 2026</span><p>Salı</p></div>
          <div class="info"><p>ORDU BELEDİYE BAŞKANLIĞINA MEMUR ALIM İLANI</p></div>
        </a>
        """
        items = parse_csb_yerel_html(sample_html, ref_date=dt.date(2026, 12, 23))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["kurum"], "Tekirdağ Büyükşehir Belediye Başkanlığı")
        self.assertEqual(items[0]["kategori"], "Belediye")
        self.assertTrue(items[0]["resmi"])

    def test_parse_osym_excludes_pdf_links(self) -> None:
        sample_html = """
        <a href="/kpss-20262-tercih">KPSS-2026/2: Bazı Kamu Kurum ve Kuruluşlarına Tercih Alınması</a>
        <a href="https://dokuman.osym.gov.tr/web/2026/tablo-1.pdf">KPSS TABLO-1 Ortaöğretim Kadroları</a>
        """
        items = parse_osym_html(sample_html, ref_date=dt.date(2026, 12, 23))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["link"], "https://www.osym.gov.tr/kpss-20262-tercih")

    def test_parse_kadro_atlasi_filters_closed_and_academic(self) -> None:
        sample_html = """
        <ul id="ilan-listesi">
          <li class="kk-ilan" data-durum="acik" data-tur="Sürekli İşçi" data-kaynak="kariyer-kapisi" data-q="saglik bakanligi 8939 surekli isci">
            <span class="kk-stamp" aria-label="Yayım tarihi: 22 ARA 2026"></span>
            <p class="kk-ilan__kurum">Sağlık Bakanlığı</p>
            <h2 class="kk-ilan__title"><a href="/ilan/saglik-2026">8.939 Sürekli İşçi Alım İlanı</a></h2>
            <p class="kk-ilan__meta"><span>Son başvuru: <strong>28.12.2026 18:00</strong></span><span>8.939<!-- --> kişi</span></p>
          </li>
          <li class="kk-ilan" data-durum="acik" data-tur="Akademik personel" data-kaynak="resmi-gazete" data-q="ogretim uyesi">
            <span class="kk-stamp" aria-label="Yayım tarihi: 23 ARA 2026"></span>
            <p class="kk-ilan__kurum">Örnek Üniversitesi</p>
            <h2 class="kk-ilan__title"><a href="/ilan/akad-2026">Öğretim Üyesi Alım İlanı</a></h2>
          </li>
          <li class="kk-ilan" data-durum="kapandi" data-tur="Personel alımı" data-kaynak="resmi-gazete" data-q="kpss">
            <span class="kk-stamp" aria-label="Yayım tarihi: 01 KAS 2026"></span>
            <p class="kk-ilan__kurum">Eski Kurum</p>
            <h2 class="kk-ilan__title"><a href="/ilan/eski-2026">KPSS Personel Alımı</a></h2>
          </li>
        </ul>
        """
        items = parse_kadro_atlasi_html(sample_html, ref_date=dt.date(2026, 12, 23))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["sonBasvuru"], "2026-12-28")
        self.assertEqual(items[0]["kontenjan"], 8939)
        self.assertFalse(items[0]["resmi"])

    def test_merge_enriches_official_without_duplication(self) -> None:
        official = [{
            "id": "kk1",
            "kurum": "Sağlık Bakanlığı",
            "baslik": "8.939 Sürekli İşçi Alım İlanı",
            "kategori": "İşçi / İŞKUR",
            "kaynak": "Kariyer Kapısı",
            "resmi": True,
            "toplayici": None,
            "yayinTarihi": "2026-12-22",
            "sonBasvuru": None,
            "kontenjan": None,
            "durum": "acik",
            "link": "https://kariyerkapisi.gov.tr/IlanDetay?i=abc",
            "ozetLink": None,
            "egitim": [],
            "puanTurleri": [],
            "ilkGorulme": None,
        }]
        agg = [
            {
                "id": "ka1",
                "kurum": "Sağlık Bakanlığı",
                "baslik": "T.C. Sağlık Bakanlığı Taşra Teşkilatı 8.939 Sürekli İşçi Alım İlanı",
                "kategori": "İşçi / İŞKUR",
                "kaynak": "Kariyer Kapısı",
                "resmi": False,
                "toplayici": "Kadro Atlası",
                "yayinTarihi": "2026-12-22",
                "sonBasvuru": "2026-12-25",
                "kontenjan": 8939,
                "durum": "acik",
                "link": "https://kadroatlasi.com.tr/ilan/saglik",
                "ozetLink": "https://kadroatlasi.com.tr/ilan/saglik",
                "egitim": [],
                "puanTurleri": [],
                "ilkGorulme": None,
            },
            {
                "id": "ka2",
                "kurum": "Balıkesir Üniversitesi Rektörlüğü",
                "baslik": "Sözleşmeli (4/B) Personel Alım İlanı",
                "kategori": "Sözleşmeli (4/B)",
                "kaynak": "Resmî Gazete",
                "resmi": False,
                "toplayici": "Kadro Atlası",
                "yayinTarihi": "2026-12-23",
                "sonBasvuru": "2027-01-06",
                "kontenjan": 2,
                "durum": "acik",
                "link": "https://kadroatlasi.com.tr/ilan/balikesir",
                "ozetLink": "https://kadroatlasi.com.tr/ilan/balikesir",
                "egitim": [],
                "puanTurleri": [],
                "ilkGorulme": None,
            },
            {
                "id": "ka_expired",
                "kurum": "Eski Kurum",
                "baslik": "Süresi Dolmuş İlan",
                "kategori": "Diğer Kamu",
                "kaynak": "Resmî Gazete",
                "resmi": False,
                "toplayici": "Kadro Atlası",
                "yayinTarihi": "2026-12-01",
                "sonBasvuru": "2026-12-20",
                "kontenjan": 5,
                "durum": "acik",
                "link": "https://kadroatlasi.com.tr/ilan/expired",
                "ozetLink": None,
                "egitim": [],
                "puanTurleri": [],
                "ilkGorulme": None,
            },
        ]
        merged = merge_listings([official], agg, ref_date=dt.date(2026, 12, 23))
        self.assertEqual(len(merged), 2)
        saglik = next(x for x in merged if "Sağlık" in x["kurum"])
        self.assertTrue(saglik["resmi"])
        self.assertEqual(saglik["link"], "https://kariyerkapisi.gov.tr/IlanDetay?i=abc")
        self.assertEqual(saglik["sonBasvuru"], "2026-12-25")
        self.assertEqual(saglik["kontenjan"], 8939)
        self.assertEqual(saglik["durum"], "son-gunler")


class TelegramNotifierTests(unittest.TestCase):
    def test_welcome_message_escapes_html_and_respects_limit(self) -> None:
        msg = format_welcome_message(
            42,
            {"Kariyer Kapısı": {"durum": "ok", "adet": 20}, "Kamu <SBB>": {"durum": "engelli_yurtdisi", "adet": 0}},
            site_url="https://example.github.io/kpss-ilan-takip/",
        )
        self.assertIn("42 güncel ilan", msg)
        self.assertIn("&lt;SBB&gt;", msg)
        self.assertLessEqual(len(msg), TELEGRAM_MAX_LEN)

    def test_batch_messages_overflow_and_escaping(self) -> None:
        items = [
            {
                "kurum": f"Kurum <{i}>",
                "baslik": f"KPSS Personel & Memur Alımı {i}",
                "kategori": "Memur (A/B Grubu)",
                "kaynak": "Kariyer Kapısı",
                "sonBasvuru": "2026-12-30",
                "kontenjan": i + 1,
                "link": f"https://kariyerkapisi.gov.tr/IlanDetay?i={i}",
            }
            for i in range(18)
        ]
        msgs = format_batch_messages(items, site_url="https://example.github.io/kpss/", max_items_per_msg=5, max_messages=3)
        self.assertEqual(len(msgs), 3)
        self.assertIn("&lt;0&gt;", msgs[0])
        self.assertIn("&amp;", msgs[0])
        self.assertIn("3 yeni ilan daha", msgs[-1])
        for m in msgs:
            self.assertLessEqual(len(m), TELEGRAM_MAX_LEN)

    def test_keyword_filter_turkish_aware(self) -> None:
        items = [
            {"kurum": "İBB", "baslik": "Zabıta Memuru Alımı", "kategori": "Belediye"},
            {"kurum": "DSİ", "baslik": "Mühendis Alımı", "kategori": "Sözleşmeli (4/B)"},
        ]
        filtered = filter_for_telegram(items, "zabita, iskur")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["kurum"], "İBB")


class NtfyNotifierTests(unittest.TestCase):
    def test_ntfy_welcome_message(self) -> None:
        title, body = format_ntfy_welcome(
            50,
            {"Kariyer Kapısı": {"durum": "ok", "adet": 30}, "Kamu İlan": {"durum": "engelli_yurtdisi", "adet": 0}},
            site_url="https://example.github.io/kpss-ilan-takip/",
        )
        self.assertTrue(title.isascii())
        self.assertIn("50 güncel ilan", body)
        self.assertIn("yurt dışı erişim kısıtlı", body)
        self.assertIn("https://example.github.io/kpss-ilan-takip/", body)

    def test_ntfy_messages_cap_overflow_and_ascii_titles(self) -> None:
        items = [
            {
                "kurum": f"ÇŞB Şanlıurfa İl Müdürlüğü İŞKUR ÖĞÜT-{i}",
                "baslik": f"Sürekli İşçi Alım İlanı {i}",
                "kategori": "İşçi / İŞKUR",
                "kaynak": "İŞKUR",
                "sonBasvuru": "2026-12-30",
                "kontenjan": 10 + i,
                "link": f"https://kariyerkapisi.gov.tr/IlanDetay?i={i}",
            }
            for i in range(8)
        ]
        msgs = format_ntfy_messages(items, site_url="https://example.github.io/kpss/", max_items=5)
        self.assertEqual(len(msgs), 6)
        for msg in msgs:
            # Header must remain strictly ASCII to prevent http.client UnicodeEncodeError.
            msg["title"].encode("ascii")
            msg["click"].encode("ascii")
        self.assertIn("3 yeni KPSS ilanı daha", msgs[-1]["body"])
        self.assertEqual(msgs[-1]["click"], "https://example.github.io/kpss/")


if __name__ == "__main__":
    unittest.main()
