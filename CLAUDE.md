# Haber BNO — çalışma notları (manager oturumları için)

- Sayfa: Instagram @haberbno (Graph API, IG_TOKEN_HABER, kullanıcı id 17841430202851200) + X @haberbno (Buffer API,
  BUFFER_API_KEY, kanal id config.yaml → buffer_x_channel). Metin: Gemini (GEMINI_API_KEY, ücretsiz katman, model zinciri writer.py).
- OWNER kararları (2026-12-27): genel gündem; TAM TARAFSIZ, partizan dil yok, kayırma yok ("kime batıyorsa batsın");
  günde 20-25 normal + en fazla 6 son dakika (OWNER 2026-12-28); gönderiler OWNER'ı beklemeden çıkar, günlük issue'da gösterilir; X için para harcanmaz.
- Doğruluk: en az 2 bağımsız medya grubu; ipucu kaynakları (Boşuna Tıklama, BPT) tek başına sebep değil; yayın yasağı/SEO elenir.
- Görsel: yalnız Wikimedia Commons serbest lisanslı (atıflı) ya da kendi çizimimiz. Ajans fotoğrafı ve gerçekçi AI fotoğrafı YASAK.
  Kişi fotoğrafı yalnız dosya adında ad-soyad varsa; mağdur/şüpheli/sıradan vatandaş için asla.
- Siteler otomatik okuyucuyu reddediyorsa (403) zorlanmaz; kaynak çıkarılır.
- Canlı/kapalı: config.yaml → live. Tarama: TR 06-02 her 10 dk, 02-06 saatte bir (watch.yml).
- X görseli: kart Buffer'a yüklenir (uploads.buffer.com, asset id) ve gönderiye eklenir; yükleme olmazsa metin gider.
- Hashtag: Instagram'da 4 konu etiketi + #haberbno (IG sınırı 5); X'te hashtag YOK (OWNER 2026-12-27).
- IG biçimi (OWNER 2026-12-29): fotoğraf gönderisi YOK; her haber ana akışta Reels (9 sn kart videosu, share_to_feed=true), Reels olmazsa yedek fotoğraf. Hikâye yalnız son dakika / 4+ kaynak.
  Reels müziği (OWNER 2026-12-29): sabit 4 parça assets/music/{sondakika,normal,iyi,kotu}.m4a (bno/music.py *_a, seed 7). Son dakika → sondakika;
  değilse writer.py mood (iyi/kotu), siyaset/yargı/ekonomi hep normal; geri kalan her şey normal.
  21:00 "Bugün Ne Oldu" (5-7 haber, kaydırmalı + X), 08:00 "Güne Başlarken" (son 11 saatten 3+ haber) kaydırmalı gönderi olarak kalır. state/summaries.json.
- Reels/hikâye üst etiketi (OWNER 2026-12-31): yalnız son dakikada "SON DAKİKA"; diğer haberlerde üst etiket YOK (tür zaten kartta yazıyor).
- YouTube (OWNER 2027-01-01): her haberin Reels videosu aynen Shorts olarak da yüklenir (publish.youtube_short; config `youtube`).
  Secret'lar bu repoda: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN_HABER; yoksa atlanır. Kanal adında/handle'ında "haber" yoksa yükleme yapılmaz
  (yanlış kanal koruması). Test: yt-check.yml. Kota: videos.insert günde 100, Google Cloud projesi diğer sayfalarla ortak.
  Asıl sınır KANALDA: yeni kanal 10 yüklemeden sonra "exceeded the number of videos" verdi (2027-01-01) → config youtube_max_24h, publish.slot
  (son dakika öncelikli, kalanı ~2 saatte bir). Kanal kimlik/geçmişle gelişmiş özellik alınca 30 yap.
- X (OWNER 2027-01-02): her haber çıktığı anda X'te de paylaşılır; günlük sayı kısıtı ve bekletip seçme YOK (denendi, OWNER geri aldırdı: geç kalıyoruz).
  28 Ara-2 Oca gönderileri neredeyse 0 gösterim aldı. Ölçüm: debug.yml module=bno.x_stats.
  Otomatik yanıt/beğeni/takip X kurallarına aykırı, YAPILMAZ; yanıtları OWNER elle yazar.
- Elle haber (isteğe bağlı `question`: videoda 2. saniyede beliren soru): manual/queue/<gün>-<konu>.json (`day` alanı şart) → nöbet döngüsü ~10 dk içinde Reels+Shorts+X çıkarır; önce manual.yml ile önizle (dosya önce manual/ altında, onaylanınca queue/ altına taşınır).
- Tanıtım gönderisi: şimdilik YOK (OWNER). X'te gelişmeleri aynı zincire ekleme: henüz yapılmadı.
