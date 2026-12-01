
from django.contrib import admin
from .models import (
    Kulup,
    Etkinlik,
    Kayit,
    Yoklama,
    YapayZekaLog,
    KulupUyelik
)


@admin.register(Kulup)
class KulupAdmin(admin.ModelAdmin):
    list_display = ['ad', 'yonetici', 'kurulus_tarihi']
    search_fields = ['ad']


@admin.register(Etkinlik)
class EtkinlikAdmin(admin.ModelAdmin):
    list_display = [
        'baslik', 'kulup', 'tarih',
        'konum', 'kontenjan', 'durum'
    ]
    list_filter = ['durum', 'kulup']
    search_fields = ['baslik']


@admin.register(Kayit)
class KayitAdmin(admin.ModelAdmin):
    list_display = [
        'kullanici', 'etkinlik',
        'kayit_tarihi', 'katildi'
    ]
    list_filter = ['katildi']


@admin.register(Yoklama)
class YoklamaAdmin(admin.ModelAdmin):
    list_display = ['kayit']


admin.site.register(YapayZekaLog)


# 11. HAFTA - KULÜP ÜYELİK YÖNETİMİ

@admin.register(KulupUyelik)
class KulupUyelikAdmin(admin.ModelAdmin):

    list_display = [
        'kullanici',
        'kulup',
        'durum',
        'rol',
        'basvuru_tarihi',
        'guncelleme_tarihi'
    ]

    list_filter = [
        'durum',
        'rol',
        'kulup'
    ]

    search_fields = [
        'kullanici__username',
        'kulup__ad'
    ]

    readonly_fields = [
        'basvuru_tarihi',
        'guncelleme_tarihi'
    ]

    ordering = ['-basvuru_tarihi']

    actions = [
        'uyelikleri_onayla',
        'uyelikleri_reddet'
    ]

    @admin.action(description='Seçili başvuruları onayla')
    def uyelikleri_onayla(self, request, queryset):
        from django.utils import timezone

        sayi = queryset.filter(
            durum='beklemede'
        ).update(
            durum='onaylandi',
            guncelleme_tarihi=timezone.now()
        )

        self.message_user(
            request,
            f'{sayi} üyelik başvurusu onaylandı.'
        )

    @admin.action(description='Seçili başvuruları reddet')
    def uyelikleri_reddet(self, request, queryset):
        from django.utils import timezone

        sayi = queryset.filter(
            durum='beklemede'
        ).update(
            durum='reddedildi',
            guncelleme_tarihi=timezone.now()
        )

        self.message_user(
            request,
            f'{sayi} üyelik başvurusu reddedildi.'
        )
