# Tech News & Creator Tracker Bot

> **Geçmiş / Tarihçe:** Bu depo daha önce **YTÜ (Yıldız Teknik Üniversitesi) duyurularını** takip eden `YTU_ANNOUNCEMENTSBOT` olarak oluşturulmuştur. Proje, teknolojik gelişmeleri, yapay zeka şirketlerini ve takip edilen içerik üreticilerini **tamamen ücretsiz** olarak izleyip Telegram üzerinden bildirim gönderecek şekilde yeniden tasarlanmıştır. Eski YTÜ duyuru takibi isteğe bağlı (opsiyonel) olarak korunmuştur.

## Özellikler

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

## Takip Edilen Kaynaklar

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

## Kurulum ve Ayarlar

### 1. Ortam Değişkenleri
`.env.example` dosyasını `.env` olarak kopyalayıp Telegram bilgilerinizi girin (GitHub Actions için repo **Settings → Secrets and variables → Actions** altına ekleyin):

```env
TELEGRAM_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
# Opsiyonel: targets.json ayarını geçersiz kılmak için
# ENABLE_YTU_ANNOUNCEMENTS=false
```

### 2. Ayarları Düzenleme (`targets.json`)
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

### 3. Yerel Çalıştırma ve Testler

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

## Proje Yapısı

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
