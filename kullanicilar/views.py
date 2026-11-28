
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Profil


def kayit(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()

            Profil.objects.get_or_create(
                kullanici=user,
                defaults={'rol': 'ogrenci'}
            )

            login(request, user)
            return redirect('anasayfa')
    else:
        form = UserCreationForm()

    return render(
        request,
        'kullanicilar/kayit.html',
        {'form': form}
    )


def giris(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('anasayfa')
    else:
        form = AuthenticationForm()

    return render(
        request,
        'kullanicilar/giris.html',
        {'form': form}
    )


def cikis(request):
    logout(request)
    return redirect('anasayfa')


@login_required
def profil(request):
    profil, created = Profil.objects.get_or_create(
        kullanici=request.user
    )

    # Yönetici rolünü Django yetkileriyle eşitle
    if request.user.is_superuser:
        if profil.rol != 'admin':
            profil.rol = 'admin'
            profil.save(update_fields=['rol'])

    elif profil.rol == 'admin':
        profil.rol = 'ogrenci'
        profil.save(update_fields=['rol'])

    # İlgi alanlarını kaydet
    if request.method == 'POST':
        profil.ilgi_alanlari = request.POST.get(
            'ilgi_alanlari', ''
        ).strip()

        profil.save(update_fields=['ilgi_alanlari'])

        messages.success(
            request,
            'İlgi alanlarınız başarıyla kaydedildi.'
        )

        return redirect('profil')

    return render(
        request,
        'kullanicilar/profil.html',
        {'profil': profil}
    )
