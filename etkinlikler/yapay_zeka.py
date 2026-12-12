import os
import re
import unicodedata
import requests
import json

from django.utils import timezone
from .models import Etkinlik, Kayit, YapayZekaLog


# API AYARLARI
OLLAMA_URL = os.getenv(
    'OLLAMA_URL',
    'http://127.0.0.1:11434/api/generate'
)

OLLAMA_MODEL = os.getenv(
    'OLLAMA_MODEL',
    'qwen2.5:0.5b'
)

OLLAMA_API_KEY = os.getenv('OLLAMA_API_KEY', '')


# KELİMELERİ DÜZENLE
def kelimeler(metin):
    metin = (metin or '').lower().replace('ı', 'i')
    metin = unicodedata.normalize('NFKD', metin)
    metin = ''.join(c for c in metin if not unicodedata.combining(c))

    gereksiz_kelimeler = {
        'atolyesi', 'atolye', 'egitim', 'egitimi',
        'ile', 've', 'bir', 'etkinlik', 'icin',
        'uygulamali', 'programi', 'semineri',
        'seminer', 'calismasi', 'konferans'
    }
    return set(re.findall(r'\w+', metin)) - gereksiz_kelimeler


# ÖNERİ VERİLERİNİ HAZIRLA
def oneri_verilerini_hazirla(kullanici):
    ilgi_alanlari = kullanici.profil.ilgi_alanlari

    gecmis_etkinlikler = list(
        Kayit.objects.filter(
            kullanici=kullanici,
            katildi=True
        ).values_list('etkinlik__baslik', flat=True)
    )

    etkinlikler = list(
        Etkinlik.objects.filter(
            durum='aktif',
            tarih__gte=timezone.now()
        ).exclude(
            kayit__kullanici=kullanici
        ).values('id', 'baslik', 'aciklama')
    )

    return {
        'ilgi_alanlari': ilgi_alanlari,
        'gecmis_etkinlikler': gecmis_etkinlikler,
        'etkinlikler': etkinlikler
    }


# KELİME EŞLEŞTİRME ALGORİTMASI
def uygun_etkinlikleri_bul(veriler):
    ilgi = kelimeler(veriler['ilgi_alanlari'])
    gecmis = kelimeler(' '.join(veriler['gecmis_etkinlikler']))
    oneriler = []

    for etkinlik in veriler['etkinlikler']:
        icerik = kelimeler(
            etkinlik['baslik'] + ' ' + (etkinlik['aciklama'] or '')
        )

        ilgi_eslesme = ilgi & icerik
        gecmis_eslesme = gecmis & icerik
        puan = len(ilgi_eslesme) * 3 + len(gecmis_eslesme) * 2

        if puan > 0:
            etkinlik = etkinlik.copy()
            etkinlik['puan'] = puan
            nedenler = []
            if ilgi_eslesme:
                nedenler.append('İlgi alanlarınızla uyumlu.')
            if gecmis_eslesme:
                nedenler.append('Geçmiş katılımlarınızla ilişkili.')
            etkinlik['neden'] = ' '.join(nedenler)
            oneriler.append(etkinlik)

    oneriler.sort(key=lambda x: x['puan'], reverse=True)
    return oneriler


# YEDEK YEREL ÖNERİ ALGORİTMASI
def etkinlik_oner(kullanici):
    veriler = oneri_verilerini_hazirla(kullanici)
    oneriler = uygun_etkinlikleri_bul(veriler)

    YapayZekaLog.objects.create(
        kullanici=kullanici,
        islem='Yerel etkinlik önerisi',
        sonuc=f'{len(oneriler)} etkinlik önerildi.',
        basarili=True
    )

    veriler['etkinlikler'] = oneriler
    veriler['oneri_kaynagi'] = 'Yerel öneri algoritması'
    return veriler


# MAKİNE ÖĞRENMESİ TABANLI ÖNERİ
def makine_ogrenmesi_oneri(kullanici):
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        veriler = oneri_verilerini_hazirla(kullanici)
        etkinlikler = veriler['etkinlikler']
        ilgi = ' '.join(sorted(kelimeler(veriler['ilgi_alanlari'])))
        gecmis = ' '.join(sorted(kelimeler(' '.join(veriler['gecmis_etkinlikler']))))

        if not etkinlikler or not (ilgi or gecmis):
            return etkinlik_oner(kullanici)

        metinler = [ilgi, gecmis]
        for etkinlik in etkinlikler:
            metin = etkinlik['baslik'] + ' ' + (etkinlik['aciklama'] or '')
            metinler.append(' '.join(sorted(kelimeler(metin))))

        vectorizer = TfidfVectorizer(token_pattern=r'(?u)\b\w+\b')
        matris = vectorizer.fit_transform(metinler)

        ilgi_benzerlikleri = cosine_similarity(matris[0:1], matris[2:]).flatten()
        gecmis_benzerlikleri = cosine_similarity(matris[1:2], matris[2:]).flatten()

        oneriler = []
        for i, etkinlik in enumerate(etkinlikler):
            ilgi_puani = float(ilgi_benzerlikleri[i])
            gecmis_puani = float(gecmis_benzerlikleri[i])

            if ilgi and gecmis:
                benzerlik = ilgi_puani * 0.6 + gecmis_puani * 0.4
            elif ilgi:
                benzerlik = ilgi_puani
            else:
                benzerlik = gecmis_puani

            if benzerlik <= 0:
                continue

            etkinlik = etkinlik.copy()
            etkinlik['puan'] = round(benzerlik * 100, 2)
            nedenler = []
            if ilgi_puani > 0:
                nedenler.append('İlgi alanlarınızla benzerlik gösteriyor.')
            if gecmis_puani > 0:
                nedenler.append('Geçmiş katılımlarınızla ilişkili.')
            etkinlik['neden'] = ' '.join(nedenler)
            oneriler.append(etkinlik)

        oneriler.sort(key=lambda x: x['puan'], reverse=True)

        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='TF-IDF etkinlik önerisi',
            sonuc=f'{len(oneriler)} etkinlik önerildi.',
            basarili=True
        )

        veriler['etkinlikler'] = oneriler
        veriler['oneri_kaynagi'] = 'TF-IDF ve Kosinüs Benzerliği'
        return veriler

    except (ImportError, ValueError, MemoryError) as hata:
        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='Makine öğrenmesi hatası',
            sonuc=type(hata).__name__,
            basarili=False
        )
        return etkinlik_oner(kullanici)


# OLLAMA YAPAY ZEKA API
def ollama_oneri(veriler):
    adaylar = uygun_etkinlikleri_bul(veriler)
    if not adaylar:
        return {'oneriler': []}

    gecerli_idler = [e['id'] for e in adaylar]
    api_verileri = {
        'etkinlikler': [
            {
                'id': e['id'],
                'baslik': e['baslik'],
                'aciklama': e['aciklama'],
                'puan': e['puan']
            }
            for e in adaylar
        ]
    }

    prompt = (
        "Sen bir kampüs etkinlik öneri asistanısın. "
        "Etkinlikleri uyum puanlarına ve içeriklerine göre değerlendir. "
        "Uygun etkinlikleri sırala. Sadece geçerli ID numaralarını kullan. "
        'JSON biçimi: {"oneriler": []}\n'
        + json.dumps(api_verileri, ensure_ascii=False)
    )

    headers = {'Content-Type': 'application/json'}
    if OLLAMA_API_KEY:
        headers['Authorization'] = f'Bearer {OLLAMA_API_KEY}'

    cevap = requests.post(
        OLLAMA_URL,
        headers=headers,
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "format": {
                "type": "object",
                "properties": {
                    "oneriler": {
                        "type": "array",
                        "items": {"type": "integer", "enum": gecerli_idler}
                    }
                },
                "required": ["oneriler"],
                "additionalProperties": False
            },
            "options": {"temperature": 0}
        },
        timeout=(3, 20) if os.getenv('RENDER') else (3, 60)
    )
    cevap.raise_for_status()
    return json.loads(cevap.json()["response"])


# YAPAY ZEKA DESTEKLİ ÖNERİ SİSTEMİ
def yapay_zeka_destekli_oneri(kullanici):
    if os.getenv('RENDER'):
        if not OLLAMA_URL.startswith('https://') or not OLLAMA_API_KEY:
            return makine_ogrenmesi_oneri(kullanici)

    veriler = oneri_verilerini_hazirla(kullanici)
    uygun_etkinlikler = uygun_etkinlikleri_bul(veriler)

    if not uygun_etkinlikler:
        return makine_ogrenmesi_oneri(kullanici)

    try:
        sonuc = ollama_oneri(veriler)
        if not isinstance(sonuc, dict):
            raise ValueError('Geçersiz JSON çıktısı')

        idler = sonuc.get('oneriler')
        if not isinstance(idler, list):
            raise ValueError('Geçersiz yapay zekâ çıktısı')

        adaylar = {e['id']: e for e in uygun_etkinlikler}
        if any(type(i) is not int or i not in adaylar for i in idler):
            raise ValueError('Geçersiz etkinlik ID')

        if not idler:
            YapayZekaLog.objects.create(
                kullanici=kullanici,
                islem='Ollama API boş öneri',
                sonuc='TF-IDF algoritması kullanıldı.',
                basarili=True
            )
            return makine_ogrenmesi_oneri(kullanici)

        oneriler = []
        for etkinlik_id in dict.fromkeys(idler):
            etkinlik = adaylar[etkinlik_id].copy()
            etkinlik['neden'] += ' Ollama yapay zekâ tarafından seçildi.'
            oneriler.append(etkinlik)

        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='Ollama API önerisi',
            sonuc=f'{len(oneriler)} etkinlik önerildi.',
            basarili=True
        )

        veriler['etkinlikler'] = oneriler
        veriler['oneri_kaynagi'] = 'Ollama Yapay Zekâ API'
        return veriler

    except (requests.RequestException, ValueError, KeyError, TypeError) as hata:
        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='Ollama API hatası',
            sonuc=type(hata).__name__,
            basarili=False
        )
        return makine_ogrenmesi_oneri(kullanici)


# ==========================================
# 12. HAFTA - YAPAY ZEKÂ İSTATİSTİK ÖZETİ
# ==========================================
def istatistik_ozeti_olustur(
    kullanici,
    toplam_etkinlik,
    toplam_kayit,
    gerceklesen_katilim,
    katilim_orani
):
    yerel_ozet = (
        f"Kampüs genelinde toplam {toplam_etkinlik} etkinlik planlanmış "
        f"ve {toplam_kayit} öğrenci kaydı alınmıştır. QR yoklama ile "
        f"gerçekleşen fiili katılım {gerceklesen_katilim} kişi olup "
        f"katılım oranı %{katilim_orani} seviyesindedir. "
        "Etkinlik öncesi hatırlatma bildirimlerini artırmak katılım "
        "oranını yükseltecektir."
    )

    try:
        if not OLLAMA_URL.startswith('https://') or not OLLAMA_API_KEY:
            return yerel_ozet

        prompt = (
            "Aşağıdaki kampüs verilerini analiz ederek sadece 2 cümlelik "
            "profesyonel bir Türkçe değerlendirme yaz. Başka hiçbir şey ekleme:\n"
            f"Etkinlik: {toplam_etkinlik}, Kayıt: {toplam_kayit}, "
            f"Katılım: {gerceklesen_katilim}, Oran: %{katilim_orani}"
        )

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {OLLAMA_API_KEY}'
        }

        cevap = requests.post(
            OLLAMA_URL,
            headers=headers,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3}
            },
            timeout=(2, 10)
        )
        cevap.raise_for_status()
        metin = cevap.json().get("response", "").strip()

        if metin and len(metin) > 25 and "kısa Türkçe" not in metin:
            YapayZekaLog.objects.create(
                kullanici=kullanici,
                islem='AI istatistik özeti',
                sonuc=metin[:200],
                basarili=True
            )
            return metin

    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass

    return yerel_ozet