from django.urls import path
from . import views

urlpatterns = [

    path('', views.anasayfa, name='anasayfa'),

    path('etkinlik/<int:pk>/',
         views.etkinlik_detay,
         name='etkinlik_detay'),

    path('etkinlik/<int:pk>/kayit/',
         views.etkinlik_kayit,
         name='etkinlik_kayit'),

    path('etkinlik/<int:pk>/qr/',
         views.qr_goster,
         name='qr_goster'),

    path('etkinlik/<int:pk>/qr-dogrula/',
         views.qr_dogrula,
         name='qr_dogrula'),

    path('kulupler/',
         views.kulup_listesi,
         name='kulup_listesi'),

    path('kulup/<int:pk>/',
         views.kulup_detay,
         name='kulup_detay'),

    # 10. HAFTA - KİŞİSEL ETKİNLİK ÖNERİLERİ

    path('oneriler/',
         views.etkinlik_onerileri,
         name='etkinlik_onerileri'),

    # 11. HAFTA - KULÜP ÜYELİK VE ROL MODÜLÜ

    path('kulup/<int:pk>/basvuru/',
         views.kulup_basvuru,
         name='kulup_basvuru'),

    path('kulup/<int:pk>/ayril/',
         views.kulup_ayril,
         name='kulup_ayril'),

    path('kuluplerim/',
         views.kuluplerim,
         name='kuluplerim'),

    path('kulup/<int:pk>/yonetim/',
         views.kulup_yonetim,
         name='kulup_yonetim'),

    path('uyelik/<int:pk>/onayla/',
         views.uyelik_onayla,
         name='uyelik_onayla'),

    path('uyelik/<int:pk>/reddet/',
         views.uyelik_reddet,
         name='uyelik_reddet'),

    # 12. HAFTA - İSTATİSTİK VE RAPORLAMA MODÜLÜ

    path('istatistikler/',
         views.istatistikler,
         name='istatistikler'),

    path('istatistikler/csv/',
         views.istatistikler_csv,
         name='istatistikler_csv'),
]