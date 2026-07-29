"""Vistas de autenticación (registro)."""

from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import RegistrationForm


def register(request):
    """
    Alta de usuario. Tras un registro válido, loguea automáticamente al
    usuario recién creado y lo manda al juego.
    """
    if request.method == "POST":
        form = RegistrationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("clicker:index")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})
