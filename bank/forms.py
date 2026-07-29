"""
Formularios del banco.

`AccountForm` es un `ModelForm` sobre `BankAccount` usado por las vistas
genéricas de creación/edición de cuentas (CBV). El `number` NO lo completa el
usuario: se autogenera en la vista (es único), y la `company` se asigna según
el usuario logueado, así que ninguno de los dos está en el formulario.
"""

from django import forms

from .models import BankAccount


class AccountForm(forms.ModelForm):
    """Alta y edición de una cuenta de la empresa del usuario."""

    class Meta:
        model = BankAccount
        fields = ["alias", "currency", "is_active"]
        labels = {
            "alias": "Alias",
            "currency": "Moneda",
            "is_active": "Activa",
        }
