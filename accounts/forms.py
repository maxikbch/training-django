"""Formularios de autenticación."""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistrationForm(UserCreationForm):
    """
    Registro de usuario.

    `UserCreationForm` ya aporta `username`, `password1` y `password2`
    (repetir contraseña), valida que coincidan y corre los validadores de
    `AUTH_PASSWORD_VALIDATORS`. Acá solo sumamos el email obligatorio.
    """

    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"]

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese email.")

        return email
