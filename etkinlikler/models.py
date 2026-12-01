
from django.db import models
from django.contrib.auth.models import User


class Kulup(models.Model):
    ad = models.CharField(max_length=200)
    aciklama = models.TextField()
    kurulus_tarihi = models.DateField()
    logo = models.ImageField(upload_to='kulup_loglari/', blank=True)
    yonetici = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='yonetilen_kulupler'
    )

    def __str__(self):
        return self.ad


class Etkinlik(models.Model):
    DURUM_SECENEKLER = [
        ('aktif', 'Aktif'),
        ('iptal', 'İptal'),
        ('tamamlandi', 'Tamamlandı'),
    ]

    baslik = models.CharField(max_length=200)
    aciklama = models.TextField()
    tarih = models.DateTimeField()
    konum = models.CharField(max_length=300)
    kulup = models.ForeignKey(Kulup, on_delete=models.CASCADE)
    kontenjan = models.IntegerField(default=50)
    durum = models.CharField(
        max_length=20,
        choices=DURUM_SECENEKLER,
        default='aktif'
    )

    def __str__(self):
        return self.baslik


class Kayit(models.Model):
    kullanici = models.ForeignKey(User, on_delete=models.CASCADE)
    etkinlik = models.ForeignKey(Etkinlik, on_delete=models.CASCADE)
    kayit_tarihi = models.DateTimeField(auto_now_add=True)
    qr_kod = models.CharField(max_length=500, blank=True)
    katildi = models.BooleanField(default=False)

    class Meta:
        unique_together = ['kullanici', 'etkinlik']

    def __str__(self):
        return f"{self.kullanici} - {self.etkinlik}"


class Yoklama(models.Model):
    kayit = models.OneToOneField(
        Kayit,
        on_delete=models.CASCADE
    )


class YapayZekaLog(models.Model):
    kullanici = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )
    islem = models.CharField(max_length=200)
    sonuc = models.TextField(blank=True)
    basarili = models.BooleanField(default=False)
    tarih = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.islem} - {self.tarih}"


# 11. HAFTA - KULÜP ÜYELİK MODELİ

class KulupUyelik(models.Model):

    DURUM_SECENEKLER = [
        ('beklemede', 'Beklemede'),
        ('onaylandi', 'Onaylandı'),
        ('reddedildi', 'Reddedildi'),
        ('ayrildi', 'Ayrıldı'),
    ]

    ROL_SECENEKLER = [
        ('uye', 'Üye'),
        ('yonetici', 'Kulüp Yöneticisi'),
    ]

    kullanici = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='kulup_uyelikleri'
    )

    kulup = models.ForeignKey(
        Kulup,
        on_delete=models.CASCADE,
        related_name='uyelikler'
    )

    durum = models.CharField(
        max_length=20,
        choices=DURUM_SECENEKLER,
        default='beklemede'
    )

    rol = models.CharField(
        max_length=20,
        choices=ROL_SECENEKLER,
        default='uye'
    )

    basvuru_tarihi = models.DateTimeField(
        auto_now_add=True
    )

    guncelleme_tarihi = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['kullanici', 'kulup'],
                name='benzersiz_kulup_uyeligi'
            )
        ]

        ordering = ['-basvuru_tarihi']

        verbose_name = 'Kulüp Üyeliği'
        verbose_name_plural = 'Kulüp Üyelikleri'

    def __str__(self):
        return (
            f"{self.kullanici.username} - "
            f"{self.kulup.ad} - "
            f"{self.get_durum_display()}"
        )
