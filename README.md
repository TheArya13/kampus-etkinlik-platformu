# 🎓 Kampüs Etkinlik ve Kulüp Yönetim Platformu

Bingöl Üniversitesi Bilişim Teknolojileri MYO  
Bilgisayar Uygulamaları I - Proje P17

**Canlı Uygulama Linki:** https://kampus-etkinlik-platformu-1.onrender.com  
**GitHub Deposu:** https://github.com/TheArya13/kampus-etkinlik-platformu

## 🚀 Proje Hakkında

Öğrencilerin kampüs etkinliklerini keşfedip kayıt olabileceği, ilgi alanlarına göre yapay zekâ destekli etkinlik önerileri alabileceği, kulüplere üye olabileceği ve QR kod ile yoklama takibi yapılabilen web tabanlı yönetim platformudur.

## 🛠️ Kullanılan Teknolojiler

- **Backend:** Python 3.12, Django
- **Veritabanı:** SQLite (Yerel Geliştirme), Neon PostgreSQL (Canlı Ortam)
- **Dağıtım (Deployment):** Render
- **Frontend:** HTML5, CSS3, Bootstrap 5
- **Yapay Zekâ & Ek Araçlar:** Gemini / LLM Destekli Öneri ve Özetleme, `qrcode`, `Pillow`

## ⚙️ Kurulum

```bash
# Projeyi klonla
git clone [https://github.com/TheArya13/kampus-etkinlik-platformu.git](https://github.com/TheArya13/kampus-etkinlik-platformu.git)

# Dizine gir
cd kampus-etkinlik-platformu

# Bağımlılıkları yükle
pip install -r requirements.txt

# Veritabanı tablolarını oluştur
python manage.py migrate

# Sunucuyu başlat
python manage.py runserver