# KPSS İlan Bülteni

Güncel KPSS ve kamu personel alım ilanlarını tek bir sade arayüzde toplayan, **%100 ücretsiz (0 TL)**, **sıfır bağımlılıklı** (Python standart kütüphanesi + statik HTML/CSS/JS) kişisel ilan takip uygulaması.

İlanlar **GitHub Actions** ile 2 saatte bir taranır, `data/ilanlar.json` güncellenir, web sitesi **GitHub Pages** üzerinden yayımlanır ve yeni ilan çıktığında **Telegram Bot** ile bildirim gönderilir.

## Veri Kaynakları

| Kaynak | Tür | Bulut (GitHub Actions) |
| --- | --- | --- |
| **Kariyer Kapısı** (`kariyerkapisi.gov.tr/rss`) | Resmî `.gov.tr` RSS | Aktif |
| **Yerel Yönetimler — ÇŞB** (`yerelyonetimler.csb.gov.tr/duyurular`) | Resmî `.gov.tr` HTML | Aktif (Belediye / Zabıta / İtfaiye) |
| **ÖSYM** (`osym.gov.tr`) | Resmî `.gov.tr` HTML | Aktif (Merkezi KPSS duyuruları) |
| **Kadro Atlası** (`kadroatlasi.com.tr/ilan`) | Yapısal derleme | Aktif (Resmî Gazete, İŞKUR, BB + son başvuru/kontenjan zenginleştirme) |
| **Kamu İlan — SBB** (`kamuilan.sbb.gov.tr`) | Resmî `.gov.tr` HTML | Yurt dışı IP engeli (`403`) nedeniyle bulutta atlanır; TR IP'de otomatik eklenir |

> Aynı ilan hem Kariyer Kapısı hem Kadro Atlası'nda varsa tekrar oluşturmaz; resmî `.gov.tr` bağlantısını koruyarak son başvuru tarihi ve kontenjan bilgisini üzerine ekler.

---

## 3 Dakikada Kurulum

### 1. GitHub deposu oluşturun ve dosyaları gönderin
Yeni bir GitHub deposu açıp (ör. `kpss-ilan-takip`) bu klasördeki dosyaları `main` dalına gönderin:

```bash
git remote add origin https://github.com/<KULLANICI_ADINIZ>/kpss-ilan-takip.git
git push -u origin main
```

### 2. Ücretsiz Telegram Bot oluşturun ve Chat ID alın
1. Telegram'da **`@BotFather`** kullanıcısını açıp `/newbot` yazın.
2. Botunuza bir ad ve kullanıcı adı verin; size verilen **`TELEGRAM_BOT_TOKEN`** değerini kopyalayın.
3. Oluşturduğunuz bota Telegram'dan **`merhaba`** gibi bir mesaj gönderin.
4. Tarayıcınızda şu adresi açın (token'ı yerine yazın):
   `https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates`
5. Çıktıdaki `"chat":{"id": 123456789 ...}` sayısal değeri sizin **`TELEGRAM_CHAT_ID`** bilginizdir.

### 3. GitHub Secrets ve Variables ekleyin
Depoda **Settings → Secrets and variables → Actions** bölümüne girin:

- **Secrets** (zorunlu):
  - `TELEGRAM_BOT_TOKEN`
  - `TELEGRAM_CHAT_ID`
- **Variables** (isteğe bağlı):
  - `SITE_URL`: GitHub Pages adresiniz (ör. `https://<kullanici>.github.io/kpss-ilan-takip/`) — bildirimlerin altına tıklanabilir site linki ekler.
  - `TELEGRAM_FILTRE`: Virgülle ayrılmış anahtar kelimeler (ör. `lisans, p3, zabıta`). Boş bırakırsanız sitedeki **tüm yeni ilanlar** Telegram'a gelir; doldurursanız web sitesinde yine tüm ilanlar görünür ama Telegram bildirimi filtrelenir.

### 4. GitHub Pages'i açın
Depoda **Settings → Pages** menüsünde:
- **Source:** `Deploy from a branch`
- **Branch:** `main` / `/ (root)` seçip **Save** deyin.

Birkaç dakika içinde siteniz `https://<kullanici>.github.io/kpss-ilan-takip/` adresinde yayında olur.

### 5. İlk testi çalıştırın
Depoda **Actions → KPSS İlan Tarama → Run workflow** butonuna tıklayın:
- Önce **`test_telegram`** kutusunu işaretleyip çalıştırın; telefonunuza test mesajı gelmelidir.
- Ardından normal çalıştırma ile (veya 2 saatlik otomatik döngüyle) ilanlar güncellenir.

> İlk çalıştırmada (`data/gorulen.json` yokken) Telegram'a tek seferlik bir özet mesajı gönderilir; sonraki çalıştırmalarda yalnızca **yeni** ilanlar bildirilir.

---

## Yerel Çalıştırma (ve TR IP ile `kamuilan.sbb.gov.tr`)

Python 3.12+ dışında hiçbir paket kurmanız gerekmez:

```bash
# Birim testler
python3 -m unittest discover -s tests -v

# Dosya yazmadan ve Telegram göndermeden önizleme
python3 -m scraper.main --dry-run

# data/ilanlar.json ve data/gorulen.json güncelle (Telegram atlamalı)
python3 -m scraper.main --no-notify

# Telegram testi
TELEGRAM_BOT_TOKEN="..." TELEGRAM_CHAT_ID="..." python3 -m scraper.main --test-telegram
```

Bu komutu Türkiye IP'li kendi bilgisayarınızda çalıştırdığınızda `kamuilan.sbb.gov.tr` de otomatik olarak taranır ve resmî listeye dahil edilir.

## Özellikler
- Türkçe karakter duyarlı anlık arama (`/` kısayolu)
- Hızlı görünüm filtreleri: `Tümü`, `Yeni`, `Son Günler`, `Yalnızca Resmî`, `Kaydedilenler`, `Okunmamışlar`
- Kategori etiketleri ve canlı sayaçlar
- Son başvuru tarihine göre kalan gün uyarısı ve kontenjana göre sıralama
- Kişisel kaydetme (★) ve incelendi (✓) işaretleri (`localStorage` — üyelik yok)
- **Kaynaklar & Ayarlar** penceresinde canlı kaynak sağlığı tablosu ve 3 seçenekli tema ayarı (Sistem / Açık / Koyu)
