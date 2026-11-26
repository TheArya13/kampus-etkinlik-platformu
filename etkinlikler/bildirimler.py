import os
import requests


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