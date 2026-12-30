# Tech News & Creator Tracker Bot

[English](#english) | [Türkçe](#türkçe)

---

## English

> **History:** This repository was originally created as `YTU_ANNOUNCEMENTSBOT` to track announcements from Yıldız Technical University (YTÜ). It has been redesigned to monitor AI/tech companies and selected content creators **100% for free** and send notifications via Telegram. Legacy YTÜ announcement tracking is preserved as an optional setting.

### Features

- **100% Free Operation:** Serverless architecture running automatically on GitHub Actions every **30 minutes** (`*/30 * * * *`) with no paid API keys required.
- **Modular Source Architecture:**
  - **YouTube (Official Atom RSS):** Tracks new uploads without API quota limits; automatically filters out **YouTube Shorts** (`exclude_youtube_shorts: true`).
  - **Company Websites (RSS & Sitemap):** Tracks official RSS feeds for OpenAI, Google DeepMind, and Google AI, and uses Anthropic's official `sitemap.xml` + OpenGraph metadata (`og:title`, `og:description`) for Anthropic news & research/engineering posts.
  - **Optional YTÜ Announcements:** Legacy YTÜ Erasmus+, School of Foreign Languages (YDY), and Student Affairs (ÖİDB) trackers can be toggled on/off from the `settings` block in `targets.json`.
- **Rich Telegram Notifications:**
  - Sends each new post as a **separate Telegram message**.
  - Includes distinctive source and platform icon badges (`🅰️`, `🤖`, `✨`, `▶️`, `🌐`, etc.) along with Telegram's compact media preview (`prefer_small_media`).
  - Displays the post title, a short excerpt, and a direct link.
- **Error Isolation & Safe First Run:**
  - Missing accounts or temporary source errors are skipped gracefully so the rest of the tracker keeps running.
  - On the first run, existing items are seeded into `state.json` without notification spam; subsequent runs notify only for newly published posts.

### Tracked Sources

| Source | Platforms |
|---|---|
| **Onur Tırpan** | YouTube (`@OnurTirpan`) |
| **Avenox** | YouTube (`@Avenoxai`) + YouTube Clips (`@avenoxkesitler`) |
| **Yıldız Dikme** | YouTube (`@YldzDikme`) |
| **Maymun Aklı** | YouTube (`@MaymunAkli`) |
| **Anthropic / Claude** | YouTube (`@anthropic-ai`, `@claude`), Web (`anthropic.com/news` & `/research`) |
| **OpenAI (GPT)** | YouTube (`@OpenAI`), Web (`openai.com/news/rss.xml`) |
| **Google (AI / DeepMind)** | YouTube (`@googledeepmind`), Web (`deepmind.google/blog`, `blog.google/.../ai`) |
| **YTÜ Announcements *(Optional)*** | Erasmus+, School of Foreign Languages (YDY), Student Affairs (ÖİDB) |

> **Why are X (Twitter) and LinkedIn excluded?**  
> The primary goal of this bot is **100% free** operation. X API v2 discontinued its free read tier for new developer accounts in favor of pay-per-use credits, and LinkedIn's official API does not allow reading third-party personal or company posts. To stay strictly within free limits, both platforms are excluded.

### Setup & Configuration

#### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your Telegram credentials (for GitHub Actions, add them under **Settings → Secrets and variables → Actions**):

```env
TELEGRAM_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
# Optional: override settings.enable_ytu_announcements
# ENABLE_YTU_ANNOUNCEMENTS=false
```

#### 2. Settings (`targets.json`)
Configure bot behavior in the top-level `settings` block of `targets.json`:

```json
"settings": {
  "enable_ytu_announcements": false,
  "exclude_youtube_shorts": true,
  "excerpt_max_length": 280,
  "use_small_media_preview": true,
  "max_seen_ids_per_source": 1500,
  "request_timeout_seconds": 15,
  "max_new_posts_per_source": 10
}
```

- **To enable legacy YTÜ announcements:** set `"enable_ytu_announcements": true` (or add `ENABLE_YTU_ANNOUNCEMENTS=true` in GitHub Actions Variables).

#### 3. Local Usage & Tests

```bash
pip install -r requirements.txt

# Dry run without sending Telegram messages or modifying state.json
python BOT.py --dry-run

# Standard run
python BOT.py
```

Run unit tests:

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Project Structure

```text
├── BOT.py                        # CLI entry point
├── targets.json                  # Settings and tracked sources
├── state.json                    # Seen post IDs (auto-updated by GitHub Actions)
├── tracker/
│   ├── models.py                 # Data models (Post, SourceConfig, Settings)
│   ├── config.py                 # Config loader and env var overrides
│   ├── state.py                  # StateManager (with legacy state.json migration)
│   ├── notifier.py               # Telegram HTML notifier
│   ├── runner.py                 # Main orchestration and error isolation
│   └── fetchers/                 # YouTube, RSS, Sitemap, and HTML selector fetchers
├── tests/                        # Pytest unit tests
└── .github/workflows/tracker.yml # 30-minute GitHub Actions workflow
```

---

## Türkçe

> **Geçmiş / Tarihçe:** Bu depo daha önce **YTÜ (Yıldız Teknik Üniversitesi) duyurularını** takip eden `YTU_ANNOUNCEMENTSBOT` olarak oluşturulmuştur. Proje, teknolojik gelişmeleri, yapay zeka şirketlerini ve takip edilen içerik üreticilerini **tamamen ücretsiz** olarak izleyip Telegram üzerinden bildirim gönderecek şekilde yeniden tasarlanmıştır. Eski YTÜ duyuru takibi isteğe bağlı (opsiyonel) olarak korunmuştur.

### Özellikler

- **%100 Ücretsiz Çalışma:** Sunucu gerektirmez; GitHub Actions üzerinde her **30 dakikada bir** (`*/30 * * * *`) otomatik çalışır ve ücretli API anahtarı istemez.
- **Modüler Kaynak Mimarisi:**
  - **YouTube (Resmi Atom RSS):** API kotası olmadan yeni videoları yakalar; **YouTube Shorts** içeriklerini otomatik olarak filtreler (`exclude_youtube_shorts: true`).
  - **Şirket Web Siteleri (RSS & Sitemap):** OpenAI, Google DeepMind ve Google AI resmi RSS akışlarını; Anthropic için ise resmi `sitemap.xml` + OpenGraph (`og:title`, `og:description`) yapısını izler.
  - **Opsiyonel YTÜ Duyuruları:** Eski YTÜ Erasmus+, YDY ve ÖİDB takibi `targets.json` içindeki `settings` bölümünden tek satırla açılıp kapatılabilir.
- **Zengin Telegram Bildirimleri:**
  - Her yeni gönderi **ayrı bir Telegram mesajı** olarak gönderilir.
  - Kaynak ve platform bilgisi ayırt edici ikon rozetleri (`🅰️`, `🤖`, `✨`, `▶️`, `🌐` vb.) ve Telegram küçük medya önizlemesi (`prefer_small_media`) ile sunulur.
  - Gönderi başlığı, kısa kesit ve doğrudan bağlantı içerir.
- **Hata İzolasyonu & Güvenli İlk Çalıştırma:**
  - Bir platformda hesabı olmayan veya geçici olarak erişilemeyen kaynaklar botu durdurmaz; diğer kaynaklar çalışmaya devam eder.
  - İlk çalıştırmada mevcut gönderiler `state.json` dosyasına kaydedilir (spam bildirimi atılmaz), sonraki çalıştırmalarda yalnızca yeni gönderiler bildirilir.

### Takip Edilen Kaynaklar

| Kaynak | Platformlar |
|---|---|
| **Onur Tırpan** | YouTube (`@OnurTirpan`) |
| **Avenox** | YouTube (`@Avenoxai`) + YouTube Yayın Kesitleri (`@avenoxkesitler`) |
| **Yıldız Dikme** | YouTube (`@YldzDikme`) |
| **Maymun Aklı** | YouTube (`@MaymunAkli`) |
| **Anthropic / Claude** | YouTube (`@anthropic-ai`, `@claude`), Web (`anthropic.com/news` & `/research`) |
| **OpenAI (GPT)** | YouTube (`@OpenAI`), Web (`openai.com/news/rss.xml`) |
| **Google (AI / DeepMind)** | YouTube (`@googledeepmind`), Web (`deepmind.google/blog`, `blog.google/.../ai`) |
| **YTÜ Duyuruları *(Opsiyonel)*** | Erasmus+, Yabancı Diller Yüksekokulu, Öğrenci İşleri |

> **Neden X (Twitter) ve LinkedIn yok?**  
> Bu botun birincil hedefi **tamamen ücretsiz** çalışmasıdır. X API v2 yeni geliştirici hesapları için ücretsiz okuma katmanını kaldırarak kullandıkça öde kredi modeline geçmiştir; LinkedIn ise üçüncü kişi/şirket gönderilerini resmi API ile okumaya izin vermemektedir. Ücretsiz sınırların dışına çıkmamak için her iki platform kapsam dışı bırakılmıştır.

### Kurulum ve Ayarlar

#### 1. Ortam Değişkenleri
`.env.example` dosyasını `.env` olarak kopyalayıp Telegram bilgilerinizi girin (GitHub Actions için repo **Settings → Secrets and variables → Actions** altına ekleyin):

```env
TELEGRAM_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
# Opsiyonel: targets.json ayarını geçersiz kılmak için
# ENABLE_YTU_ANNOUNCEMENTS=false
```

#### 2. Ayarları Düzenleme (`targets.json`)
`targets.json` dosyasının üst kısmındaki `settings` bloğundan bot davranışını kolayca yönetebilirsiniz:

```json
"settings": {
  "enable_ytu_announcements": false,
  "exclude_youtube_shorts": true,
  "excerpt_max_length": 280,
  "use_small_media_preview": true,
  "max_seen_ids_per_source": 1500,
  "request_timeout_seconds": 15,
  "max_new_posts_per_source": 10
}
```

- **Eski YTÜ duyurularını açmak için:** `"enable_ytu_announcements": true` yapın (veya GitHub Actions Variables içine `ENABLE_YTU_ANNOUNCEMENTS=true` ekleyin).

#### 3. Yerel Çalıştırma ve Testler

```bash
pip install -r requirements.txt

# Gerçek Telegram mesajı göndermeden / state.json değiştirmeden kuru çalıştırma
python BOT.py --dry-run

# Normal çalıştırma
python BOT.py
```

Birim testlerini çalıştırmak için:

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Proje Yapısı

```text
├── BOT.py                        # CLI giriş noktası
├── targets.json                  # Ayarlar (settings) ve takip edilen kaynaklar
├── state.json                    # Görülen gönderi ID'leri (GitHub Actions ile güncellenir)
├── tracker/
│   ├── models.py                 # Veri modelleri (Post, SourceConfig, Settings)
│   ├── config.py                 # Konfigürasyon yükleyici ve ortam değişkeni desteği
│   ├── state.py                  # StateManager (eski state.json uyumlu göç dahil)
│   ├── notifier.py               # Telegram HTML bildirim yöneticisi
│   ├── runner.py                 # Ana iş akışı ve hata izolasyonu
│   └── fetchers/                 # YouTube, RSS, Sitemap ve HTML seçici modülleri
├── tests/                        # Pytest birim testleri
└── .github/workflows/tracker.yml # 30 dakikalık otomatik GitHub Actions iş akışı
```
