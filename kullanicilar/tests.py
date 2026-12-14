from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()


class KullaniciTemelTest(TestCase):

  def setUp(self):
    self.user = User.objects.create_user(
        username="test_ogrenci",
        email="ogrenci@kampus.edu.tr",
        password="GucluSifre123!",
    )

  def test_kullanici_olusturma(self):
    self.assertEqual(User.objects.count(), 1)
    self.assertEqual(self.user.username, "test_ogrenci")

  def test_giris_islemi(self):
    giris_basarili = self.client.login(
        username="test_ogrenci", password="GucluSifre123!"
    )
    self.assertTrue(giris_basarili)