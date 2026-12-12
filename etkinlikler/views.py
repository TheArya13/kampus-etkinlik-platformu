from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db.models import Count, Q

from .models import Etkinlik, Kulup, Kayit, Yoklama, KulupUyelik
from .bildirimler import bildirim_gonder
from .yapay_zeka import yapay_zeka_destekli_oneri, istatistik_ozeti_olustur
from kullanicilar.models import Profil

import qrcode
import io
import base64
import secrets
import json
import csv


# ANA SAYFA
def anasayfa(request):
    etkinlikler = Etkinlik.objects.filter(
        durum='aktif',
        tarih__gte=timezone.now()
    ).order_by('tarih')

    return render(request, 'etkinlikler/anasayfa.html', {
        'etkinlikler': etkinlikler
    })


# ETKİNLİK DETAY
def etkinlik_detay(request, pk):
    etkinlik = get_object_or_404(Etkinlik, pk=pk)
    kayitli = False

    if request.user.is_authenticated:
        kayitli = Kayit.objects.filter(
            kullanici=request.user,
            etkinlik=etkinlik
        ).exists()

    kayit_acik = (
        etkinlik.durum == 'aktif'
        and etkinlik.tarih >= timezone.now()
    )

    return render(request, 'etkinlikler/etkinlik_detay.html', {
        'etkinlik': etkinlik,
        'kayitli': kayitli,
        'kayit_acik': kayit_acik
    })


# ETKİNLİĞE KAYIT
@login_required
def etkinlik_kayit(request, pk):
    etkinlik = get_object_or_404(Etkinlik, pk=pk)

    if etkinlik.durum != 'aktif':
        messages.error(
            request,
            'Bu etkinlik için kayıt kabul edilmiyor.'
        )
        return redirect('etkinlik_detay', pk=pk)

    if etkinlik.tarih < timezone.now():
        messages.error(
            request,
            'Tarihi geçmiş etkinliklere kayıt yapılamaz.'
        )
        return redirect('etkinlik_detay', pk=pk)

    if Kayit.objects.filter(
        kullanici=request.user,
        etkinlik=etkinlik
    ).exists():
        messages.info(
            request,
            'Bu etkinliğe zaten kayıtlısınız.'
        )
        return redirect('etkinlik_detay', pk=pk)

    if Kayit.objects.filter(
        etkinlik=etkinlik
    ).count() >= etkinlik.kontenjan:
        messages.error(request, 'Kontenjan dolu.')
        return redirect('etkinlik_detay', pk=pk)

    Kayit.objects.create(
        kullanici=request.user,
        etkinlik=etkinlik,
        qr_kod=secrets.token_urlsafe(16)
    )

    # 9. HAFTA - BİLDİRİM API
    if bildirim_gonder(request.user.email, etkinlik.baslik):
        messages.info(
            request,
            'Anlık bildirim başarıyla gönderildi.'
        )
    else:
        messages.warning(
            request,
            'Kayıt başarılı ancak anlık bildirim gönderilemedi.'
        )

    messages.success(
        request,
        'Kayıt işleminiz tamamlandı.'
    )

    return redirect('etkinlik_detay', pk=pk)


# KULÜP LİSTESİ
def kulup_listesi(request):
    kulupler = Kulup.objects.all()

    return render(request, 'etkinlikler/kulup_listesi.html', {
        'kulupler': kulupler
    })


# KULÜP YÖNETİCİSİ YETKİ KONTROLÜ
def kulup_yonetebilir(kullanici, kulup):
    return kullanici.is_authenticated and (
        kullanici.is_superuser
        or kulup.yonetici_id == kullanici.id
    )


# KULÜP DETAY
def kulup_detay(request, pk):
    kulup = get_object_or_404(Kulup, pk=pk)

    etkinlikler = Etkinlik.objects.filter(
        kulup=kulup
    ).order_by('-tarih')

    uyelik = None

    if request.user.is_authenticated:
        uyelik = KulupUyelik.objects.filter(
            kullanici=request.user,
            kulup=kulup
        ).first()

    uye_sayisi = KulupUyelik.objects.filter(
        kulup=kulup,
        durum='onaylandi'
    ).count()

    return render(request, 'etkinlikler/kulup_detay.html', {
        'kulup': kulup,
        'etkinlikler': etkinlikler,
        'uyelik': uyelik,
        'uye_sayisi': uye_sayisi,
        'yonetebilir': kulup_yonetebilir(
            request.user, kulup
        )
    })


# QR KODUNU GÖSTER
@login_required
def qr_goster(request, pk):
    etkinlik = get_object_or_404(Etkinlik, pk=pk)

    kayit = Kayit.objects.filter(
        kullanici=request.user,
        etkinlik=etkinlik
    ).first()

    if kayit is None:
        messages.error(
            request,
            'Bu etkinliğe kayıtlı olmadan QR kod alamazsınız.'
        )
        return redirect('etkinlik_detay', pk=pk)

    if not kayit.qr_kod:
        kayit.qr_kod = secrets.token_urlsafe(16)
        kayit.save(update_fields=['qr_kod'])

    qr = qrcode.make(kayit.qr_kod)

    buffer = io.BytesIO()
    qr.save(buffer, format='PNG')

    qr_base64 = base64.b64encode(
        buffer.getvalue()
    ).decode()

    return render(request, 'etkinlikler/qr_goster.html', {
        'etkinlik': etkinlik,
        'qr_base64': qr_base64,
        'kayit': kayit
    })


# QR DOĞRULAMA VE YOKLAMA
@login_required
@require_POST
def qr_dogrula(request, pk):
    etkinlik = get_object_or_404(Etkinlik, pk=pk)

    if not (
        request.user.is_staff
        or etkinlik.kulup.yonetici_id == request.user.id
    ):
        return HttpResponseForbidden(
            'QR doğrulama yetkiniz yok.'
        )

    token = request.POST.get('qr_kod', '').strip()

    if not token:
        messages.error(
            request,
            'QR kodu boş olamaz.'
        )
        return redirect('etkinlik_detay', pk=pk)

    kayit = Kayit.objects.filter(
        etkinlik=etkinlik,
        qr_kod=token
    ).first()

    if kayit is None:
        messages.error(
            request,
            'Geçersiz QR kodu.'
        )
        return redirect('etkinlik_detay', pk=pk)

    if kayit.katildi:
        messages.info(
            request,
            'Bu katılım zaten kaydedilmiş.'
        )
        return redirect('etkinlik_detay', pk=pk)

    kayit.katildi = True
    kayit.save(update_fields=['katildi'])

    Yoklama.objects.get_or_create(kayit=kayit)

    messages.success(
        request,
        'QR doğrulandı. Katılım başarıyla kaydedildi.'
    )

    return redirect('etkinlik_detay', pk=pk)


# 10. HAFTA - YAPAY ZEKA DESTEKLİ ETKİNLİK ÖNERİLERİ
@login_required
def etkinlik_onerileri(request):

    Profil.objects.get_or_create(
        kullanici=request.user
    )

    veriler = yapay_zeka_destekli_oneri(request.user)

    return render(
        request,
        'etkinlikler/etkinlik_onerileri.html',
        veriler
    )


# ==========================================
# 11. HAFTA - KULÜP ÜYELİK VE ROL MODÜLÜ
# ==========================================


# KULÜBE ÜYELİK BAŞVURUSU
@login_required
@require_POST
def kulup_basvuru(request, pk):

    kulup = get_object_or_404(Kulup, pk=pk)

    if kulup_yonetebilir(request.user, kulup):
        messages.info(
            request,
            'Bu kulübü yönetme yetkiniz zaten var.'
        )
        return redirect('kulup_detay', pk=pk)

    uyelik, olusturuldu = KulupUyelik.objects.get_or_create(
        kullanici=request.user,
        kulup=kulup,
        defaults={
            'durum': 'beklemede',
            'rol': 'uye'
        }
    )

    if olusturuldu:
        messages.success(
            request,
            'Üyelik başvurunuz başarıyla gönderildi.'
        )

    elif uyelik.durum == 'beklemede':
        messages.info(
            request,
            'Başvurunuz zaten değerlendirme aşamasında.'
        )

    elif uyelik.durum == 'onaylandi':
        messages.info(
            request,
            'Bu kulübe zaten üyesiniz.'
        )

    elif uyelik.durum in ['reddedildi', 'ayrildi']:

        guncellenen = KulupUyelik.objects.filter(
            pk=uyelik.pk,
            durum__in=['reddedildi', 'ayrildi']
        ).update(
            durum='beklemede',
            rol='uye',
            basvuru_tarihi=timezone.now(),
            guncelleme_tarihi=timezone.now()
        )

        if guncellenen:
            messages.success(
                request,
                'Yeni üyelik başvurunuz gönderildi.'
            )
        else:
            messages.info(
                request,
                'Üyelik durumunuz değişti. Tekrar kontrol edin.'
            )

    return redirect('kulup_detay', pk=pk)


# KULÜPTEN AYRILMA
@login_required
@require_POST
def kulup_ayril(request, pk):

    kulup = get_object_or_404(Kulup, pk=pk)

    if kulup.yonetici_id == request.user.id:
        messages.error(
            request,
            'Kulüp yöneticisi görevini devretmeden ayrılamaz.'
        )
        return redirect('kulup_detay', pk=pk)

    guncellenen = KulupUyelik.objects.filter(
        kullanici=request.user,
        kulup=kulup,
        durum__in=['onaylandi', 'beklemede']
    ).update(
        durum='ayrildi',
        rol='uye',
        guncelleme_tarihi=timezone.now()
    )

    if guncellenen:
        messages.success(
            request,
            'Üyeliğiniz veya başvurunuz sonlandırıldı.'
        )
    else:
        messages.warning(
            request,
            'Aktif üyeliğiniz veya bekleyen başvurunuz yok.'
        )

    return redirect('kulup_detay', pk=pk)


# ÖĞRENCİNİN KULÜPLERİ
@login_required
def kuluplerim(request):

    uyelikler = KulupUyelik.objects.filter(
        kullanici=request.user
    ).select_related('kulup')

    yonetilen_kulupler = Kulup.objects.filter(
        yonetici=request.user
    )

    return render(request, 'etkinlikler/kuluplerim.html', {
        'uyelikler': uyelikler,
        'yonetilen_kulupler': yonetilen_kulupler
    })


# KULÜP YÖNETİCİSİ PANELİ
@login_required
def kulup_yonetim(request, pk):

    kulup = get_object_or_404(Kulup, pk=pk)

    if not kulup_yonetebilir(request.user, kulup):
        return HttpResponseForbidden(
            'Bu kulübü yönetme yetkiniz yok.'
        )

    basvurular = KulupUyelik.objects.filter(
        kulup=kulup,
        durum='beklemede'
    ).select_related('kullanici')

    uyeler = KulupUyelik.objects.filter(
        kulup=kulup,
        durum='onaylandi'
    ).select_related('kullanici')

    reddedilenler = KulupUyelik.objects.filter(
        kulup=kulup,
        durum='reddedildi'
    ).select_related('kullanici')

    return render(request, 'etkinlikler/kulup_yonetim.html', {
        'kulup': kulup,
        'basvurular': basvurular,
        'uyeler': uyeler,
        'reddedilenler': reddedilenler,
        'basvuru_sayisi': basvurular.count(),
        'uye_sayisi': uyeler.count()
    })


# ÜYELİK BAŞVURUSUNU ONAYLA
@login_required
@require_POST
def uyelik_onayla(request, pk):

    uyelik = get_object_or_404(
        KulupUyelik.objects.select_related('kulup'),
        pk=pk
    )

    if not kulup_yonetebilir(request.user, uyelik.kulup):
        return HttpResponseForbidden(
            'Başvuru onaylama yetkiniz yok.'
        )

    guncellenen = KulupUyelik.objects.filter(
        pk=uyelik.pk,
        durum='beklemede'
    ).update(
        durum='onaylandi',
        rol='uye',
        guncelleme_tarihi=timezone.now()
    )

    if guncellenen:
        messages.success(
            request,
            'Üyelik başvurusu onaylandı.'
        )
    else:
        messages.warning(
            request,
            'Bu başvuru zaten değerlendirilmiş veya iptal edilmiş.'
        )

    return redirect('kulup_yonetim', pk=uyelik.kulup_id)


# ÜYELİK BAŞVURUSUNU REDDET
@login_required
@require_POST
def uyelik_reddet(request, pk):

    uyelik = get_object_or_404(
        KulupUyelik.objects.select_related('kulup'),
        pk=pk
    )

    if not kulup_yonetebilir(request.user, uyelik.kulup):
        return HttpResponseForbidden(
            'Başvuru reddetme yetkiniz yok.'
        )

    guncellenen = KulupUyelik.objects.filter(
        pk=uyelik.pk,
        durum='beklemede'
    ).update(
        durum='reddedildi',
        rol='uye',
        guncelleme_tarihi=timezone.now()
    )

    if guncellenen:
        messages.success(
            request,
            'Üyelik başvurusu reddedildi.'
        )
    else:
        messages.warning(
            request,
            'Bu başvuru zaten değerlendirilmiş veya iptal edilmiş.'
        )

    return redirect('kulup_yonetim', pk=uyelik.kulup_id)


# ==========================================
# 12. HAFTA - İSTATİSTİK VE RAPORLAMA MODÜLÜ
# ==========================================
@login_required
def istatistikler(request):
    kulupler = Kulup.objects.annotate(
        etkinlik_sayisi=Count('etkinlik', distinct=True),
        uye_sayisi=Count(
            'uyelikler',
            filter=Q(uyelikler__durum='onaylandi'),
            distinct=True
        )
    )

    kulup_adlari = [k.ad for k in kulupler]
    etkinlik_sayilari = [k.etkinlik_sayisi for k in kulupler]
    uye_sayilari = [k.uye_sayisi for k in kulupler]

    toplam_etkinlik = Etkinlik.objects.count()
    toplam_kayit = Kayit.objects.count()
    gerceklesen_katilim = Kayit.objects.filter(katildi=True).count()
    katilim_orani = (
        round((gerceklesen_katilim / toplam_kayit * 100), 1)
        if toplam_kayit > 0 else 0
    )

    ai_ozet = istatistik_ozeti_olustur(
        request.user,
        toplam_etkinlik,
        toplam_kayit,
        gerceklesen_katilim,
        katilim_orani
    )

    return render(request, 'etkinlikler/istatistikler.html', {
        'kulup_adlari': json.dumps(kulup_adlari),
        'etkinlik_sayilari': json.dumps(etkinlik_sayilari),
        'uye_sayilari': json.dumps(uye_sayilari),
        'toplam_etkinlik': toplam_etkinlik,
        'toplam_kayit': toplam_kayit,
        'gerceklesen_katilim': gerceklesen_katilim,
        'katilim_orani': katilim_orani,
        'ai_ozet': ai_ozet,
    })


@login_required
def istatistikler_csv(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="kampus_istatistik_raporu.csv"'

    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Etkinlik Adi', 'Kulup', 'Tarih', 'Kontenjan', 'Kayit Sayisi', 'QR ile Katilan', 'Katilim Orani (%)'])

    etkinlikler = Etkinlik.objects.select_related('kulup').all().order_by('-tarih')
    for etkinlik in etkinlikler:
        kayit_sayisi = Kayit.objects.filter(etkinlik=etkinlik).count()
        katilan_sayisi = Kayit.objects.filter(etkinlik=etkinlik, katildi=True).count()
        oran = round((katilan_sayisi / kayit_sayisi * 100), 1) if kayit_sayisi > 0 else 0

        writer.writerow([
            etkinlik.baslik,
            etkinlik.kulup.ad,
            etkinlik.tarih.strftime('%d.%m.%Y %H:%M'),
            etkinlik.kontenjan,
            kayit_sayisi,
            katilan_sayisi,
            oran
        ])

    return response