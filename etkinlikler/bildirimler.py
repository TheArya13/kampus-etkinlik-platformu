import os
import requests
from datetime import timedelta
from django.utils import timezone


def bildirim_gonder(email, etkinlik_adi):
    kanal = os.getenv("NTFY_TOPIC")

    if not kanal:
        return False

    try:
        response = requests.post(
            f"https://ntfy.sh/{kanal}",
            data="Etkinlik kaydi basariyla tamamlandi.",
            headers={
                "Title": "Kampus Etkinlik Platformu",
                "Priority": "default"
            },
            timeout=10
        )

        response.raise_for_status()
        return True

    except requests.exceptions.RequestException:
        return False


def yaklasan_etkinlik_hatirlatmalari():
    from .models import Kayit

    kanal = os.getenv("NTFY_TOPIC")
    if not kanal:
        return 0

    simdi = timezone.now()
    yirmi_dort_saat_sonra = simdi + timedelta(hours=24)

    yaklasan_kayitlar = Kayit.objects.filter(
        etkinlik__durum="aktif",
        etkinlik__tarih__gte=simdi,
        etkinlik__tarih__lte=yirmi_dort_saat_sonra,
        katildi=False
    ).select_related("kullanici", "etkinlik")

    gonderilen_sayisi = 0
    for kayit in yaklasan_kayitlar:
        try:
            mesaj = (
                f"Hatirlatma: {kayit.etkinlik.baslik} etkinligi "
                f"24 saat icinde ({kayit.etkinlik.tarih.strftime('%d.%m.%Y %H:%M')}) basliyor."
            )
            response = requests.post(
                f"https://ntfy.sh/{kanal}",
                data=mesaj.encode("utf-8"),
                headers={
                    "Title": "Kampus Etkinlik Platformu",
                    "Priority": "default"
                },
                timeout=10
            )
            response.raise_for_status()
            gonderilen_sayisi += 1
        except requests.exceptions.RequestException:
            continue

    return gonderilen_sayisi