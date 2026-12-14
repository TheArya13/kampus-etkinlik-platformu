from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Etkinlik, Kayit, Kulup, KulupUyelik, Yoklama


class EtkinlikSayfaTest(TestCase):

  def test_ana_sayfa_erisim(self):
    response = self.client.get("/")
    self.assertIn(response.status_code, [200, 302])


class EtkinlikModelTest(TestCase):

  def setUp(self):
    self.yonetici = User.objects.create_user(
        username="kulup_baskani", password="Sifre123!"
    )
    self.ogrenci = User.objects.create_user(
        username="katilimci_ogrenci", password="Sifre123!"
    )
    self.kulup = Kulup.objects.create(
        ad="Yazılım Topluluğu",
        aciklama="Kampüs yazılım ve yapay zeka kulübü",
        kurulus_tarihi=date(2024, 10, 1),
        yonetici=self.yonetici,
    )
    self.etkinlik = Etkinlik.objects.create(
        baslik="Django Test Atölyesi",
        aciklama="Birim testleri öğreniyoruz",
        tarih=timezone.now() + timedelta(days=3),
        konum="Mühendislik Fakültesi B-102",
        kulup=self.kulup,
    )

  def test_etkinlik_varsayilan_degerler(self):
    self.assertEqual(self.etkinlik.kontenjan, 50)
    self.assertEqual(self.etkinlik.durum, "aktif")
    self.assertEqual(str(self.etkinlik), "Django Test Atölyesi")

  def test_etkinlik_kayit_ve_mukerrer_engeli(self):
    kayit = Kayit.objects.create(
        kullanici=self.ogrenci,
        etkinlik=self.etkinlik,
        qr_kod="QR-12345",
    )
    self.assertFalse(kayit.katildi)

    with self.assertRaises(IntegrityError):
      Kayit.objects.create(kullanici=self.ogrenci, etkinlik=self.etkinlik)

  def test_yoklama_ve_kulup_uyelik(self):
    kayit = Kayit.objects.create(
        kullanici=self.ogrenci, etkinlik=self.etkinlik
    )
    yoklama = Yoklama.objects.create(kayit=kayit)
    self.assertEqual(yoklama.kayit, kayit)

    uyelik = KulupUyelik.objects.create(
        kullanici=self.ogrenci, kulup=self.kulup
    )
    self.assertEqual(uyelik.durum, "beklemede")
    self.assertEqual(uyelik.rol, "uye")

    with self.assertRaises(IntegrityError):
      KulupUyelik.objects.create(kullanici=self.ogrenci, kulup=self.kulup)


class EtkinlikGorunumTest(TestCase):

  def setUp(self):
    self.ogrenci = User.objects.create_user(
        username="gorunum_ogrenci", password="Sifre123!"
    )
    self.kulup = Kulup.objects.create(
        ad="Bilim Kulübü",
        aciklama="Kampüs bilim topluluğu",
        kurulus_tarihi=date(2024, 9, 15),
    )
    self.etkinlik = Etkinlik.objects.create(
        baslik="Yapay Zeka Semineri",
        aciklama="Kampüste AI uygulamaları",
        tarih=timezone.now() + timedelta(days=5),
        konum="Konferans Salonu",
        kulup=self.kulup,
    )

  def test_genel_sayfalar_erisilebilir(self):
    for url_adi in ["anasayfa", "kulup_listesi", "istatistikler"]:
      response = self.client.get(reverse(url_adi))
      self.assertIn(response.status_code, [200, 302])

    detay_url = reverse("etkinlik_detay", kwargs={"pk": self.etkinlik.pk})
    response = self.client.get(detay_url)
    self.assertIn(response.status_code, [200, 302])

  def test_giris_yapmis_kullanici_sayfalari(self):
    self.client.login(username="gorunum_ogrenci", password="Sifre123!")
    for url_adi in ["etkinlik_onerileri", "kuluplerim", "istatistikler_csv"]:
      response = self.client.get(reverse(url_adi))
      self.assertEqual(response.status_code, 200)


class EtkinlikSenaryoTest(TestCase):

  def setUp(self):
    self.yonetici = User.objects.create_user(
        username="senaryo_yonetici", password="Sifre123!"
    )
    self.ogrenci = User.objects.create_user(
        username="senaryo_ogrenci",
        email="ogrenci@kampus.edu.tr",
        password="Sifre123!",
    )
    self.ogrenci2 = User.objects.create_user(
        username="senaryo_ogrenci2", password="Sifre123!"
    )
    self.kulup = Kulup.objects.create(
        ad="Robotik Kulübü",
        aciklama="Otonom sistemler kulübü",
        kurulus_tarihi=date(2024, 11, 1),
        yonetici=self.yonetici,
    )
    self.etkinlik = Etkinlik.objects.create(
        baslik="ROS2 Eğitimi",
        aciklama="Temel robotik yazılım eğitimi",
        tarih=timezone.now() + timedelta(days=4),
        konum="Lab 3",
        kulup=self.kulup,
        kontenjan=1,
    )

  @patch("etkinlikler.views.bildirim_gonder", return_value=True)
  def test_kayit_kontenjan_ve_qr_yoklama_akisi(self, mock_bildirim):
    # 1. Öğrenci etkinliğe kayıt olur
    self.client.login(username="senaryo_ogrenci", password="Sifre123!")
    self.client.get(reverse("etkinlik_kayit", kwargs={"pk": self.etkinlik.pk}))

    kayit = Kayit.objects.get(
        kullanici=self.ogrenci, etkinlik=self.etkinlik
    )
    self.assertTrue(len(kayit.qr_kod) > 0)
    self.assertFalse(kayit.katildi)

    # 2. Kontenjan 1 olduğu için ikinci öğrenci kayıt olamamalı
    self.client.login(username="senaryo_ogrenci2", password="Sifre123!")
    self.client.get(reverse("etkinlik_kayit", kwargs={"pk": self.etkinlik.pk}))
    self.assertEqual(Kayit.objects.filter(etkinlik=self.etkinlik).count(), 1)

    # 3. Kulüp yöneticisi QR kod ile yoklama alır
    self.client.login(username="senaryo_yonetici", password="Sifre123!")
    self.client.post(
        reverse("qr_dogrula", kwargs={"pk": self.etkinlik.pk}),
        {"qr_kod": kayit.qr_kod},
    )

    kayit.refresh_from_db()
    self.assertTrue(kayit.katildi)
    self.assertTrue(Yoklama.objects.filter(kayit=kayit).exists())

  def test_kulup_basvuru_ve_yonetici_onay_akisi(self):
    # 1. Öğrenci kulübe başvurur
    self.client.login(username="senaryo_ogrenci", password="Sifre123!")
    self.client.post(reverse("kulup_basvuru", kwargs={"pk": self.kulup.pk}))

    uyelik = KulupUyelik.objects.get(
        kullanici=self.ogrenci, kulup=self.kulup
    )
    self.assertEqual(uyelik.durum, "beklemede")

    # 2. Yönetici başvuruyu onaylar
    self.client.login(username="senaryo_yonetici", password="Sifre123!")
    self.client.post(reverse("uyelik_onayla", kwargs={"pk": uyelik.pk}))

    uyelik.refresh_from_db()
    self.assertEqual(uyelik.durum, "onaylandi")