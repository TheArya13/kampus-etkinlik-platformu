import re
import unicodedata
import requests
import json

from django.utils import timezone
from .models import Etkinlik, Kayit, YapayZekaLog


def kelimeler(metin):
    metin = metin.lower().replace('ı', 'i')
    metin = unicodedata.normalize('NFKD', metin)

    metin = ''.join(
        c for c in metin
        if not unicodedata.combining(c)
    )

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


# YEDEK YEREL ÖNERİ ALGORİTMASI
def etkinlik_oner(kullanici):
    veriler = oneri_verilerini_hazirla(kullanici)

    ilgi = kelimeler(veriler['ilgi_alanlari'])

    gecmis = kelimeler(
        ' '.join(veriler['gecmis_etkinlikler'])
    )

    oneriler = []

    for etkinlik in veriler['etkinlikler']:

        icerik = kelimeler(
            etkinlik['baslik'] + ' ' +
            etkinlik['aciklama']
        )

        ilgi_eslesme = ilgi & icerik
        gecmis_eslesme = gecmis & icerik

        puan = (
            len(ilgi_eslesme) * 3 +
            len(gecmis_eslesme) * 2
        )

        if puan > 0:
            etkinlik['puan'] = puan

            nedenler = []

            if ilgi_eslesme:
                nedenler.append(
                    'İlgi alanlarınızla uyumlu.'
                )

            if gecmis_eslesme:
                nedenler.append(
                    'Geçmiş katılımlarınızla ilişkili.'
                )

            etkinlik['neden'] = ' '.join(nedenler)

            oneriler.append(etkinlik)

    oneriler.sort(
        key=lambda x: x['puan'],
        reverse=True
    )

    YapayZekaLog.objects.create(
        kullanici=kullanici,
        islem='Yerel etkinlik önerisi',
        sonuc=f'{len(oneriler)} etkinlik önerildi.',
        basarili=True
    )

    veriler['etkinlikler'] = oneriler
    veriler['oneri_kaynagi'] = 'Yerel öneri algoritması'

    return veriler


# OLLAMA YAPAY ZEKA API
def ollama_oneri(veriler):

    prompt = (
        "Öğrencinin ilgi alanlarına ve geçmiş "
        "katılımlarına göre uygun etkinlikleri seç. "
        "Sadece konu bakımından ilişkili etkinlikleri öner. "
        "Atölye ve eğitim gibi genel kelimeleri "
        "benzerlik nedeni olarak kullanma. "
        "Sadece verilen etkinlik ID numaralarını kullan. "
        "Uygun etkinlik yoksa boş liste döndür. "
        'JSON biçimi: {"oneriler": []}\n'
        + json.dumps(veriler, ensure_ascii=False)
    )

    cevap = requests.post(
        "http://127.0.0.1:11434/api/generate",
        json={
            "model": "qwen2.5:0.5b",
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0
            }
        },
        timeout=(3, 60)
    )

    cevap.raise_for_status()

    return json.loads(
        cevap.json()["response"]
    )


# YAPAY ZEKA DESTEKLİ ÖNERİ SİSTEMİ
def yapay_zeka_destekli_oneri(kullanici):

    veriler = oneri_verilerini_hazirla(kullanici)

    if not veriler['etkinlikler']:
        return etkinlik_oner(kullanici)

    try:
        sonuc = ollama_oneri(veriler)

        if not isinstance(sonuc, dict):
            raise ValueError('Geçersiz JSON çıktısı')

        idler = sonuc.get('oneriler')

        if not isinstance(idler, list):
            raise ValueError('Geçersiz yapay zekâ çıktısı')

        adaylar = {
            e['id']: e
            for e in veriler['etkinlikler']
        }

        if any(
            type(i) is not int or i not in adaylar
            for i in idler
        ):
            raise ValueError('Geçersiz etkinlik ID')

        oneriler = []

        for etkinlik_id in dict.fromkeys(idler):

            etkinlik = adaylar[etkinlik_id].copy()

            etkinlik['neden'] = (
                'Yapay zekâ tarafından profilinize '
                'uygun olarak seçildi.'
            )

            etkinlik['puan'] = 'AI seçimi'

            oneriler.append(etkinlik)

        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='Ollama API önerisi',
            sonuc=f'{len(oneriler)} etkinlik önerildi.',
            basarili=True
        )

        veriler['etkinlikler'] = oneriler

        veriler['oneri_kaynagi'] = (
            'Ollama Yapay Zekâ API'
        )

        return veriler

    except (
        requests.RequestException,
        ValueError,
        KeyError,
        TypeError
    ) as hata:

        YapayZekaLog.objects.create(
            kullanici=kullanici,
            islem='Ollama API hatası',
            sonuc=type(hata).__name__,
            basarili=False
        )

        return etkinlik_oner(kullanici)