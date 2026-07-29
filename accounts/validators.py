"""
Validadores de contraseña personalizados.

Se enchufan en `AUTH_PASSWORD_VALIDATORS` (settings), así corren en cualquier
lugar donde Django valide contraseñas: el registro de hoy y, más adelante,
cambios de contraseña. El mínimo de 8 caracteres lo cubre el
`MinimumLengthValidator` incorporado; acá validamos las clases de caracteres.
"""

from django.core.exceptions import ValidationError


class ComplexPasswordValidator:
    """Exige minúsculas, mayúsculas y números en la contraseña."""

    def validate(self, password, user=None):
        errors = []

        if not any(char.islower() for char in password):
            errors.append("una letra minúscula")

        if not any(char.isupper() for char in password):
            errors.append("una letra mayúscula")

        if not any(char.isdigit() for char in password):
            errors.append("un número")

        if errors:
            raise ValidationError(
                "La contraseña debe incluir al menos %(faltantes)s.",
                code="password_no_complexity",
                params={"faltantes": ", ".join(errors)},
            )

    def get_help_text(self):
        return (
            "La contraseña debe incluir al menos una letra minúscula, "
            "una mayúscula y un número."
        )
