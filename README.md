# KPSS İlan Bülteni

Güncel KPSS ve kamu personel alım ilanlarını tek bir sade arayüzde toplayan, **%100 ücretsiz (0 TL)**, **sıfır bağımlılıklı** (Python 3.12 standart kütüphanesi + statik HTML/CSS/JS) kişisel ilan takip uygulaması.

İlanlar **GitHub Actions** ile otomatik taranır, `data/ilanlar.json` güncellenir, web sitesi **GitHub Pages** üzerinden yayımlanır ve yeni ilan çıktığında **Telegram Bot** veya alternatif olarak **`ntfy.sh`** ile bildirim gönderilir.

## Veri Kaynakları

| Kaynak | Tür | Bulut (GitHub Actions) |
| --- | --- | --- |
| **Kariyer Kapısı** (`kariyerkapisi.gov.tr/rss`) | Resmî `.gov.tr` RSS | Aktif |
| **Yerel Yönetimler — ÇŞB** (`yerelyonetimler.csb.gov.tr/duyurular`) | Resmî `.gov.tr` HTML | Zaman zaman yurt dışı zaman aşımı olabilir |
| **ÖSYM** (`osym.gov.tr/SinavGrubu/Index/3`) | Resmî `.gov.tr` HTML | Aktif (Merkezi KPSS duyuruları) |
| **Kadro Atlası** (`kadroatlasi.com.tr/ilan`) | Yapısal derleme | Aktif (Resmî Gazete, İŞKUR, BB + son başvuru/kontenjan zenginleştirme) |
| **Kamu İlan — SBB** (`kamuilan.sbb.gov.tr`) | Resmî `.gov.tr` HTML | Yurt dışı IP engeli (`403`) nedeniyle bulutta atlanır; TR IP'de otomatik eklenir |

> Aynı ilan hem Kariyer Kapısı hem Kadro Atlası'nda varsa tekrar oluşturmaz; resmî `.gov.tr` bağlantısını koruyarak son başvuru tarihi ve kontenjan bilgisini üzerine ekler.

---

## 1. Projeyi Kendi Hesabınıza Alma (Fork)

Başka birinin hesabına **Collaborator olarak eklenmenize gerek yoktur**; herkes kendi GitHub hesabında ücretsiz ve bağımsız olarak çalıştırabilir:

1. [`https://github.com/omerokumus1/kpss-ilan-takip`](https://github.com/omerokumus1/kpss-ilan-takip) sayfasını açın.
2. Sağ üstteki **Fork** butonuna tıklayıp **Create fork** diyerek deponun bir kopyasını kendi GitHub hesabınıza alın.
3. Bundan sonraki tüm adımları **kendi oluşturduğunuz fork deposunda** (`https://github.com/<KULLANICI_ADINIZ>/kpss-ilan-takip`) uygulayın. Bu sayede tüm tarama, kota ve bildirim ayarları tamamen size ait olur ve kimseyle token/şifre paylaşılmaz.

---

## 2. GitHub Actions Kurulumu ve Zamanlama Ayarı

GitHub güvenlik gereği fork edilen depolarda zamanlanmış görevleri varsayılan olarak kapalı başlatır. Kendi kopyanızda açmak için:

1. Deponuzda **Actions** sekmesine girin.
2. Ekranda çıkan **"I understand my workflows, go ahead and enable them"** butonuna tıklayın.
3. **Settings → Actions → General** sayfasında en alttaki **Workflow permissions** bölümünün **`Read and write permissions`** olarak seçili olduğundan emin olun (botun `data/ilanlar.json` ve `data/gorulen.json` dosyalarını güncelleyebilmesi için gereklidir).
4. Sol menüden **KPSS İlan Tarama** iş akışını seçip sağdaki **Run workflow** butonuyla dilediğiniz zaman manuel tarama başlatabilirsiniz.

### Tarama Sıklığını Değiştirme

`.github/workflows/tara.yml` dosyasındaki `cron` satırını düzenleyebilirsiniz (saatler UTC'dir; Türkiye saati UTC+3):

| İstenen Sıklık | `cron` İfadesi |
| --- | --- |
| **2 saatte bir** (varsayılan) | `"17 */2 * * *"` |
| **6 saatte bir** | `"17 */6 * * *"` |
| **Günde 2 kez (TR 09:00 ve 18:00)** | `"0 6,15 * * *"` |
| **Günde 1 kez (TR 09:30)** | `"30 6 * * *"` |

> **60 Gün Kuralı:** GitHub, depoda 60 gün boyunca hiçbir yeni commit/işlem olmazsa zamanlanmış (`schedule`) görevleri otomatik duraklatır. Böyle bir durumda **Actions** sekmesinden tek tıkla yeniden etkinleştirebilirsiniz.

---

## 3. GitHub Pages ile Canlı Siteyi Açma

1. Kendi deponuzda **Settings → Pages** menüsüne girin.
2. **Source:** `Deploy from a branch`
3. **Branch:** `main` / `/ (root)` seçip **Save** deyin.
4. Birkaç dakika içinde siteniz şu adreste yayına girer:
   `https://<KULLANICI_ADINIZ>.github.io/kpss-ilan-takip/`
5. Bildirim mesajlarının altına sitenizin tıklanabilir linkini eklemek için **Settings → Secrets and variables → Actions → Variables** sekmesinde **New repository variable** diyerek şunu ekleyin:
   - **Name:** `SITE_URL`
   - **Value:** `https://<KULLANICI_ADINIZ>.github.io/kpss-ilan-takip/`

---

## 4. Bildirim Kurulumu — Yöntem A: Telegram Bot (Önerilen)

Mesaj limiti pratikte yoktur, bildirimler sohbet geçmişinde kalır ve linklere tek dokunuşla ulaşabilirsiniz.

### Adım 1: Bot oluşturun (`TELEGRAM_BOT_TOKEN`)
1. Telegram'da **`@BotFather`** hesabını açın ve **`/newbot`** mesajını gönderin.
2. Botunuza bir görünen ad (ör. `KPSS İlan Takip`) ve sonu `bot` ile biten benzersiz bir kullanıcı adı (ör. `benim_kpss_takip_bot`) verin.
3. `@BotFather`'ın gönderdiği uzun HTTP API anahtarını (**`TELEGRAM_BOT_TOKEN`**) kopyalayın. *(Bu anahtarı kimseyle paylaşmayın ve koda yazmayın.)*

### Adım 2: Chat ID öğrenin (`TELEGRAM_CHAT_ID`)
1. Oluşturduğunuz bota Telegram'dan tıklayıp **Start / Başlat** deyin ve **`merhaba`** gibi bir mesaj gönderin.
2. Tarayıcınızda aşağıdaki adresi açın (`<TOKEN>` yerine bot token'ınızı yapıştırın):
   ```text
   https://api.telegram.org/bot<TOKEN>/getUpdates
   ```
3. Açılan JSON çıktısındaki `"chat":{"id": 123456789 ...}` sayısal değeri sizin **`TELEGRAM_CHAT_ID`** bilginizdir.
   - **İpucu (Grup / Kanal bildirimi):** Bildirimlerin bir gruba veya kanala düşmesini istiyorsanız botu gruba/kanala ekleyin (kanal için yönetici yapın), bir mesaj yazın ve aynı `getUpdates` çıktısından `-100` ile başlayan grup/kanal ID'sini alın.

### Adım 3: GitHub Secrets ve (İsteğe Bağlı) Filtre Ekleyin
Deponuzda **Settings → Secrets and variables → Actions** sayfasını açın:

- **Secrets** sekmesine (**New repository secret**):
  - `TELEGRAM_BOT_TOKEN` → Adım 1'de aldığınız anahtar
  - `TELEGRAM_CHAT_ID` → Adım 2'de aldığınız sayısal ID
- **Variables** sekmesine *(isteğe bağlı)*:
  - `BILDIRIM_FILTRE` *(eski adıyla `TELEGRAM_FILTRE` de desteklenir)*: Virgülle ayrılmış anahtar kelimeler (ör. `lisans, p3, zabıta`). Boş bırakırsanız sitedeki **tüm yeni ilanlar** bildirilir; doldurursanız web sitesinde yine tüm ilanlar görünür ama bildirimler filtrelenir.

### Adım 4: Test Edin
**Actions → KPSS İlan Tarama → Run workflow** butonuna tıklayın ve **`test_telegram`** kutusunu işaretleyip çalıştırın. Telegram'dan *"Test Bildirimi"* mesajı geliyorsa kurulum tamamlanmıştır.

---

## 5. Alternatif Bildirim Yöntemleri (Telegram Kullanmadan)

### Alternatif 1: `ntfy.sh` (Hazır Destekli, Hesap Gerektirmez, 0 TL)

Telegram hesabı veya bot oluşturmadan doğrudan telefona push bildirim almak istiyorsanız proje **`ntfy.sh` desteğini yerleşik olarak içerir**:

1. Telefonunuza ücretsiz **ntfy** uygulamasını (Android / iOS) kurun veya tarayıcıdan [`https://ntfy.sh/app`](https://ntfy.sh/app) adresini açın.
2. Uygulamada **`+` (Subscribe to topic)** diyerek **tahmin edilmesi zor, uzun bir kanal adı** belirleyip abone olun (ör. `kpss-takip-9x4m2p7q-istanbul`).
   - *Güvenlik notu:* Ücretsiz `ntfy.sh` sunucusunda kanal adı şifre gibidir; herkesin tahmin edemeyeceği rastgele karakterler ekleyin.
3. Deponuzda **Settings → Secrets and variables → Actions → Secrets** sekmesine tek bir secret ekleyin:
   - `NTFY_TOPIC` → belirlediğiniz kanal adı
   - *(İsteğe bağlı — **Variables** sekmesi):* Kendi sunucunuzu kullanıyorsanız `NTFY_SERVER` (varsayılan: `https://ntfy.sh`) ve anahtar kelime filtresi için `BILDIRIM_FILTRE`.
4. **Actions → KPSS İlan Tarama → Run workflow** menüsünde **`test_ntfy`** kutusunu işaretleyip çalıştırarak telefonunuza bildirim geldiğini doğrulayın.

> Ücretsiz `ntfy.sh` planında günde 250 bildirim limiti vardır ve bildirim geçmişi 12 saat saklanır; kişisel KPSS takibi için fazlasıyla yeterlidir. İsterseniz hem Telegram'ı hem `ntfy.sh`'yi aynı anda da kullanabilirsiniz.

### Alternatif 2: Discord Webhook (0 TL)

Telegram ve `ntfy.sh` yerine kendi Discord sunucunuza bildirim düşürmek isterseniz:

1. Kendi özel Discord sunucunuzda bir kanal açın → **Kanal Ayarları → Entegrasyonlar → Webhook'lar → Yeni Webhook** deyip **Webhook URL'sini** kopyalayın.
2. Depoda **Secrets** sekmesine `DISCORD_WEBHOOK_URL` olarak ekleyin ve `.github/workflows/tara.yml` `env:` bölümüne `DISCORD_WEBHOOK_URL: ${{ secrets.DISCORD_WEBHOOK_URL }}` satırını ekleyin.
3. `scraper/main.py` içinden hiçbir dış paket gerektirmeden şu kısa Python fonksiyonunu çağırabilirsiniz:

```python
import json, urllib.request

def send_discord(webhook_url: str, text: str) -> bool:
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps({"content": text[:1900]}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "kpss-ilan-takip/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300
```

### Alternatif 3: JSON Verisi + Make / n8n / IFTTT / E-posta

Her tarama sonunda `https://<KULLANICI_ADINIZ>.github.io/kpss-ilan-takip/data/ilanlar.json` dosyası güncel olarak yayımlanır. Bu JSON adresini **n8n**, **Make**, **Zapier** veya kendi e-posta/WhatsApp otomasyon akışınıza bağlayıp özel bildirim kuralları tanımlayabilirsiniz.

---

## 6. Yerel Çalıştırma (ve TR IP ile `kamuilan.sbb.gov.tr`)

Python 3.12+ dışında hiçbir paket kurmanız gerekmez:

```bash
# Birim testler
python3 -m unittest discover -s tests -v

# Dosya yazmadan ve bildirim göndermeden önizleme (Telegram + ntfy)
python3 -m scraper.main --dry-run

# data/ilanlar.json ve data/gorulen.json güncelle (bildirim atlamalı)
python3 -m scraper.main --no-notify

# Telegram testi
TELEGRAM_BOT_TOKEN="..." TELEGRAM_CHAT_ID="..." python3 -m scraper.main --test-telegram

# ntfy.sh testi
NTFY_TOPIC="rastgele-gizli-kanal-adiniz" python3 -m scraper.main --test-ntfy
```

Bu komutu Türkiye IP'li kendi bilgisayarınızda çalıştırdığınızda `kamuilan.sbb.gov.tr` de otomatik olarak taranır ve resmî listeye dahil edilir.

---

## Özellikler
- Türkçe karakter duyarlı anlık arama (`/` kısayolu)
- Hızlı görünüm filtreleri: `Tümü`, `Yeni`, `Son Günler`, `Yalnızca Resmî`, `Kaydedilenler`, `Okunmamışlar`
- Kategori etiketleri ve canlı sayaçlar
- Son başvuru tarihine göre kalan gün uyarısı ve kontenjana göre sıralama
- Kişisel kaydetme (★) ve incelendi (✓) işaretleri (`localStorage` — üyelik yok)
- **Kaynaklar & Ayarlar** penceresinde canlı kaynak sağlığı tablosu ve 3 seçenekli tema ayarı (Sistem / Açık / Koyu)
- İlk çalışma notu: Depodaki `data/gorulen.json` dosyasını silerseniz bir sonraki ilk taramada tüm ilanları tek tek spamlemek yerine tek seferlik özet mesajı gönderilir; sonraki çalışmalarda yalnızca **yeni** ilanlar bildirilir.
