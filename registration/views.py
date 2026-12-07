from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import IntegrityError, transaction
from .forms import RegistroForm, correo_en_uso, MENSAJE_EMAIL_DUPLICADO


# Inicio de sesión
def inicio(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            usuario = form.get_user()
            login(request, usuario)

            destino = request.POST.get('next') or 'home'
            return redirect(destino)

    else:
        form = AuthenticationForm()

    return render(request, 'registration/login.html', {
        'form': form
    })


# Registro de usuarios
def registro(request):
    if request.method == 'POST':
        form = RegistroForm(request.POST)

        if form.is_valid():
            try:
                # El índice de la base de datos protege incluso ante dos
                # registros simultáneos con el mismo correo electrónico.
                with transaction.atomic():
                    usuario = form.save()
            except IntegrityError:
                if correo_en_uso(form.cleaned_data['email']):
                    form.add_error('email', MENSAJE_EMAIL_DUPLICADO)
                else:
                    raise
            else:
                login(request, usuario)
                return redirect('home')

    else:
        form = RegistroForm()

    return render(request, 'registration/registro.html', {
        'form': form
    })


# Perfil del usuario
@login_required
def perfil(request):
    return render(request, 'registration/perfil.html')
