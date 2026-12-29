# Mongel Coffee — Atelier Workshop Studio (5 Ajanlı Kafe Etkinlik & Instagram Sistemi)

**Mongel Coffee — *"Savored with Soul"*** için geliştirilmiş; **5 uzman ajanlı**, bölge & fiyat araştırması yapan, teknik malzeme/yapım rehberi çıkaran, **Nano Banana** ile Mongel maskotlu Instagram görselleri ve baskıya hazır QR afişler üreten web tabanlı atölye yönetim stüdyosu.

## 5 Uzman Ajan Ekibi

1. **01 — Bölge & Pazar Araştırmacısı:** Bulunduğunuz semtteki kafe/atölyeleri, güncel sanat/tasarım trendlerini ve gerçek bilet fiyatlarını araştırır.
2. **02 — Proje Geliştirici & Fiyat Stratejisti:** Ham workshop fikrinizi yaratıcı dokunuşlarla geliştirir; bölge ortalamasına göre kişi başı ve ikili bilet fiyatını gerekçesiyle belirler.
3. **03 — Atölye Teknik Eğitmeni & Malzeme Uzmanı:** Kişi başı malzeme listesini, her malzemenin nasıl kullanılacağını, dakika dakika yapım aşamalarını, sık yapılan hataları ve temizlik/bakım notlarını hazırlar.
4. **04 — Instagram İçerik Stratejisti:** Editoryal Türkçe post metni, 4 slayt Carousel planı, 3 kare etkileşimli Story, Reels senaryosu ve hashtag seti yazar.
5. **05 — Görsel Yönetmen (Nano Banana + Mongel Tasarım Stüdyosu):** `assets/` klasöründeki 16 kanatlı maymun maskotundan konuya uygun olanı seçip **4:5 Feed** & **9:16 Story** görselleri üretir; kota dolarsa otomatik alt sürüme (`Nano Banana 3 → 2.1 → 2 Lite → Kotasız Mongel Maskot Afişi`) geçer.

## Öne Çıkan Özellikler

- **Marka Kimliği & Asset Yükleyici (`assets/`):** SVG, AI, PDF, PNG, JPG, WEBP, GIF, BMP, TIFF, ICO formatlarını otomatik yüksek çözünürlüklü PNG'ye çevirir, renk paletini çıkarır ve 16 Mongel maskotunu tema etiketleriyle (`Seramik & Kil`, `Mum & Huzur`, `Kahve & Matcha` vb.) eşleştirir.
- **Sıfır Canva Tasarım Stüdyosu:** Tek tıkla **4 Slayt Hazır PNG Carousel (`1080×1350`)**, **A4 Kafe Cam/Masa QR Afişi (`1240×1754`)** ve **Aylık Atölye Takvimi** üretir (resmi palet `#FCFCEF`, `#20284C`, `#C9D9F1`, `#3D1534` + `Ink Free` tipografi).
- **Gerçek Kâr & Doluluk Hesaplayıcı:** Kişi başı malzeme, kafe ikramı ve eğitmen maliyetlerine göre başabaş kişi sayısı ile %60 / %100 dolulukta net kârı canlı hesaplar.
- **HTML + ZIP Paket İndirme:** Görseller, `.txt` post metni, 4 slayt Carousel PNG'leri, A4 QR afişi ve yazdırılabilir/PDF yapılabilir `.html` operasyon & yapım rehberleri tek ZIP'te indirilir.
- **Hibrit Çalışma:** Antigravity üzerinde tamamen API anahtarsız çalışır; isteğe bağlı olarak **Kafe Profili** sekmesinden Gemini API anahtarı eklenerek doğrudan Nano Banana API görsel üretimi de aktifleştirilebilir.

## Kurulum & Çalıştırma

```powershell
# 1) Sanal ortam oluşturun ve paketleri kurun
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) Uygulamayı başlatın
.\.venv\Scripts\python.exe run.py
```

Tarayıcıda açın: **`http://127.0.0.1:8095`**

*(İlk açılışta `assets/manifest.json` içindeki tüm Mongel Coffee logoları, marka rehberi ve 16 kanatlı maymun maskotu otomatik olarak veritabanına yüklenir.)*

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
