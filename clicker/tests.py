"""
Tests del clicker con el estado persistido en la base de datos.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import GameState
from .services.costs import get_generator_cost


class ClickerAuthTests(TestCase):
    def test_index_requires_login(self):
        response = self.client.get(reverse("clicker:index"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_click_requires_login(self):
        response = self.client.post(reverse("clicker:click"))
        self.assertEqual(response.status_code, 302)


class ClickerStateTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="jugador", password="unaClaveSegura123"
        )
        self.client.force_login(self.user)

    def test_click_creates_and_persists_state(self):
        self.assertFalse(GameState.objects.filter(user=self.user).exists())

        response = self.client.post(reverse("clicker:click"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["state"]["coins"], 1)

        state = GameState.objects.get(user=self.user)
        self.assertEqual(state.coins, 1)

    def test_buy_generator_deducts_coins(self):
        state = GameState.objects.create(user=self.user, coins=100)

        response = self.client.post(reverse("clicker:buy_generator"))
        self.assertEqual(response.status_code, 200)

        state.refresh_from_db()
        self.assertEqual(state.generators, 1)
        self.assertEqual(state.coins, 100 - get_generator_cost(0))

    def test_buy_generator_rejects_when_broke(self):
        GameState.objects.create(user=self.user, coins=0)

        response = self.client.post(reverse("clicker:buy_generator"))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

    def test_offline_production_credited(self):
        GameState.objects.create(
            user=self.user,
            coins=0,
            generators=2,
            last_collection=timezone.now() - timedelta(seconds=10),
        )

        response = self.client.post(reverse("clicker:collect_generators"))
        self.assertEqual(response.status_code, 200)
        # 2 generadores * ~10s = ~20 monedas
        self.assertGreaterEqual(response.json()["state"]["coins"], 20)

    def test_reset_restores_initial_values(self):
        GameState.objects.create(
            user=self.user, coins=999, generators=5, click_upgrade_level=3
        )

        response = self.client.post(reverse("clicker:reset_game"))
        self.assertEqual(response.status_code, 200)

        state = GameState.objects.get(user=self.user)
        self.assertEqual(state.coins, 0)
        self.assertEqual(state.generators, 0)
        self.assertEqual(state.click_upgrade_level, 0)
        self.assertEqual(state.coins_per_click, 1)
