"""
Tests del clicker con el estado persistido en la base de datos.
"""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bank.models import BankTransaction
from bank.services.deposits import deposit_coins
from bank.services.provisioning import get_or_create_coin_account

from .models import GameState
from .services.costs import get_generator_cost
from .services.game_state import serialize_state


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
        # El signal de alta ya dejó la partida creada en cero; el click la sube.
        self.assertEqual(GameState.objects.get(user=self.user).coins, 0)

        response = self.client.post(reverse("clicker:click"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["state"]["coins"], 1)

        state = GameState.objects.get(user=self.user)
        self.assertEqual(state.coins, 1)

    def test_buy_generator_deducts_coins(self):
        state, _ = GameState.objects.update_or_create(
            user=self.user, defaults={"coins": 100}
        )

        response = self.client.post(reverse("clicker:buy_generator"))
        self.assertEqual(response.status_code, 200)

        state.refresh_from_db()
        self.assertEqual(state.generators, 1)
        self.assertEqual(state.coins, 100 - get_generator_cost(0))

    def test_buy_generator_rejects_when_broke(self):
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": 0}
        )

        response = self.client.post(reverse("clicker:buy_generator"))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

    def test_offline_production_credited(self):
        GameState.objects.update_or_create(
            user=self.user,
            defaults={
                "coins": 0,
                "generators": 2,
                "last_collection": timezone.now() - timedelta(seconds=10),
            },
        )

        response = self.client.post(reverse("clicker:collect_generators"))
        self.assertEqual(response.status_code, 200)
        # 2 generadores * ~10s = ~20 monedas
        self.assertGreaterEqual(response.json()["state"]["coins"], 20)

    def test_reset_restores_initial_values(self):
        GameState.objects.update_or_create(
            user=self.user,
            defaults={"coins": 999, "generators": 5, "click_upgrade_level": 3},
        )

        response = self.client.post(reverse("clicker:reset_game"))
        self.assertEqual(response.status_code, 200)

        state = GameState.objects.get(user=self.user)
        self.assertEqual(state.coins, 0)
        self.assertEqual(state.generators, 0)
        self.assertEqual(state.click_upgrade_level, 0)
        self.assertEqual(state.coins_per_click, 1)


class SerializeStateContractTests(TestCase):
    """
    `serialize_state` es el contrato JSON que consume el frontend (ui.js). Si
    cambian las claves acá hay que tocar `render()` en ui.js; este test evita
    que se desincronicen en silencio.
    """

    def test_claves_del_estado_serializado(self):
        state = GameState(coins=10, coins_per_click=1, generators=2)

        self.assertEqual(
            set(serialize_state(state)),
            {
                "coins",
                "coins_per_click",
                "click_upgrade_level",
                "click_upgrade_cost",
                "generators",
                "generator_cost",
                "coins_per_second",
            },
        )


class DepositEndpointTests(TestCase):
    """Puente clicker -> banco (movido desde bank/tests.py con la inversión)."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "clienta", password="unaClaveSegura123"
        )

    def _set_coins(self, coins):
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": coins}
        )

    def test_deposito_vacia_monedas_del_juego_al_banco(self):
        self.client.force_login(self.user)
        self._set_coins(500)

        response = self.client.post(reverse("clicker:deposit"))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["bank_balance"], 500)
        self.assertEqual(data["state"]["coins"], 0)

        account = get_or_create_coin_account(self.user)
        self.assertEqual(account.balance, Decimal("500"))

    def test_deposito_sin_monedas_devuelve_400(self):
        self.client.force_login(self.user)
        self._set_coins(0)

        response = self.client.post(reverse("clicker:deposit"))

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

    def test_deposito_sin_login_redirige(self):
        # El clicker usa @login_required: anónimo redirige al login (302),
        # a diferencia del helper 403-JSON que usaba el banco.
        response = self.client.post(reverse("clicker:deposit"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])


class WithdrawEndpointTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "clienta2", password="unaClaveSegura123"
        )

    def _set_coins(self, coins):
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": coins}
        )

    def test_retiro_pasa_monedas_del_banco_al_juego(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 400)
        self._set_coins(0)

        response = self.client.post(reverse("clicker:withdraw"), {"amount": 150})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["bank_balance"], 250)
        self.assertEqual(data["state"]["coins"], 150)

    def test_retiro_sin_monto_saca_todo(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 400)
        self._set_coins(10)

        response = self.client.post(reverse("clicker:withdraw"))

        data = response.json()
        self.assertEqual(data["bank_balance"], 0)
        self.assertEqual(data["state"]["coins"], 410)

    def test_retiro_sin_saldo_devuelve_400(self):
        self.client.force_login(self.user)
        self._set_coins(0)

        response = self.client.post(reverse("clicker:withdraw"))

        self.assertEqual(response.status_code, 400)

    def test_retiro_sin_login_redirige(self):
        response = self.client.post(reverse("clicker:withdraw"))

        self.assertEqual(response.status_code, 302)


class BridgeAtomicityTests(TestCase):
    """
    El puente depósito/retiro corre dentro de `transaction.atomic()`: si algo
    falla a mitad de camino, no debe quedar medio aplicado (crédito en el banco
    sin descontar del juego, o viceversa) — así se cierra la duplicación de
    monedas.

    Nota sobre concurrencia: la carrera real entre dos requests se resuelve con
    `select_for_update` sobre la partida, pero eso NO se testea acá porque los
    tests corren en SQLite en memoria, donde el lock es no-op y no se comparten
    conexiones entre threads. En SQLite la garantía la da el rollback atómico
    (lo que sí verifican estos tests); en Postgres, además, el lock serializa.
    """

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "atomica", password="unaClaveSegura123"
        )
        self.client.force_login(self.user)
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": 300}
        )

    def test_deposito_hace_rollback_si_falla_el_guardado(self):
        # Simula un fallo justo después de acreditar en el banco, antes de
        # vaciar las monedas del juego: la transacción debe revertir todo.
        with mock.patch(
            "clicker.views.bank_bridge_views.save_game_state",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("clicker:deposit"))

        # Ni crédito huérfano en el banco ni monedas descontadas en el juego.
        account = get_or_create_coin_account(self.user)
        self.assertEqual(account.balance, Decimal("0"))
        self.assertEqual(
            BankTransaction.objects.filter(account=account).count(), 0
        )
        self.assertEqual(GameState.objects.get(user=self.user).coins, 300)

    def test_retiro_hace_rollback_si_falla_el_guardado(self):
        deposit_coins(self.user, 200)

        with mock.patch(
            "clicker.views.bank_bridge_views.save_game_state",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse("clicker:withdraw"), {"amount": 50}
                )

        # El retiro no se aplicó: el saldo del banco sigue completo.
        account = get_or_create_coin_account(self.user)
        self.assertEqual(account.balance, Decimal("200"))
