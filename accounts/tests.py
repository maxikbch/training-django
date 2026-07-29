"""Tests del sistema de usuarios: validador, formulario y vista de registro."""

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .forms import RegistrationForm
from .validators import ComplexPasswordValidator


class ComplexPasswordValidatorTests(TestCase):
    def setUp(self):
        self.validator = ComplexPasswordValidator()

    def test_accepts_password_with_all_classes(self):
        # No debe lanzar excepción.
        self.validator.validate("Abcd1234")

    def test_rejects_password_without_uppercase(self):
        with self.assertRaises(ValidationError):
            self.validator.validate("abcd1234")

    def test_rejects_password_without_lowercase(self):
        with self.assertRaises(ValidationError):
            self.validator.validate("ABCD1234")

    def test_rejects_password_without_digit(self):
        with self.assertRaises(ValidationError):
            self.validator.validate("Abcdefgh")


class RegistrationFormTests(TestCase):
    def _data(self, **overrides):
        data = {
            "username": "jugador",
            "email": "jugador@example.com",
            "password1": "Xk7pQr2m",
            "password2": "Xk7pQr2m",
        }
        data.update(overrides)
        return data

    def test_valid_form(self):
        form = RegistrationForm(data=self._data())
        self.assertTrue(form.is_valid(), form.errors)

    def test_password_mismatch(self):
        form = RegistrationForm(data=self._data(password2="Xk7pQr9z"))
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_weak_password_rejected(self):
        form = RegistrationForm(
            data=self._data(password1="abcdefgh", password2="abcdefgh")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_duplicate_email_rejected(self):
        User.objects.create_user(
            username="otro", email="jugador@example.com", password="Abcd1234"
        )
        form = RegistrationForm(data=self._data())
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)


class RegisterViewTests(TestCase):
    def test_get_renders_form(self):
        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.context["form"], RegistrationForm)

    def test_successful_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "jugador",
                "email": "jugador@example.com",
                "password1": "Xk7pQr2m",
                "password2": "Xk7pQr2m",
            },
        )

        self.assertRedirects(response, reverse("clicker:index"))
        self.assertTrue(User.objects.filter(username="jugador").exists())
        # La sesión quedó autenticada (auto-login).
        self.assertIn("_auth_user_id", self.client.session)

    def test_invalid_registration_does_not_create_user(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "jugador",
                "email": "jugador@example.com",
                "password1": "abcdefgh",
                "password2": "abcdefgh",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="jugador").exists())
