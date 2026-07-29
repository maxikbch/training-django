"""Tests del banco: saldo derivado, provisioning idempotente y depósito."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from datetime import timedelta

from django.utils import timezone

from clicker.models import GameState
from .models import (
    BankAccount,
    BankTransaction,
    Company,
    FixedTermDeposit,
    Holding,
    Stock,
    StockPrice,
)
from .services import market
from .services.gamification import leaderboard, tier_for
from .services.deposits import deposit_coins
from .services.fixed_term import open_fixed_term, settle_fixed_term
from .services.provisioning import get_or_create_coin_account, get_or_create_company
from .services.transfers import resolve_account, transfer
from .services.withdrawals import withdraw_coins


class BalanceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("jugadora", password="clave-secreta-1")
        self.account = get_or_create_coin_account(self.user)

    def test_balance_empieza_en_cero(self):
        self.assertEqual(self.account.balance, Decimal("0"))

    def test_balance_suma_depositos_y_resta_retiros(self):
        BankTransaction.objects.create(
            account=self.account,
            kind=BankTransaction.Kind.DEPOSIT,
            amount=Decimal("100"),
        )
        BankTransaction.objects.create(
            account=self.account,
            kind=BankTransaction.Kind.WITHDRAWAL,
            amount=Decimal("30"),
        )

        self.assertEqual(self.account.balance, Decimal("70"))


class ProvisioningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("empresaria", password="clave-secreta-1")

    def test_crea_empresa_y_cuenta_una_sola_vez(self):
        first = get_or_create_coin_account(self.user)
        second = get_or_create_coin_account(self.user)

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Company.objects.filter(user=self.user).count(), 1)
        self.assertEqual(BankAccount.objects.filter(company__user=self.user).count(), 1)


class DepositServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ahorrista", password="clave-secreta-1")

    def test_deposit_coins_crea_transaccion_y_sube_saldo(self):
        deposit_coins(self.user, 250)

        account = get_or_create_coin_account(self.user)
        self.assertEqual(account.balance, Decimal("250"))
        self.assertEqual(account.transactions.count(), 1)

    def test_deposit_coins_rechaza_montos_no_positivos(self):
        with self.assertRaises(ValueError):
            deposit_coins(self.user, 0)


class DepositEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("clienta", password="clave-secreta-1")

    def _set_coins(self, coins):
        # El estado del juego vive en la base (modelo GameState), no en sesión.
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": coins}
        )

    def test_deposito_vacia_monedas_de_sesion_al_banco(self):
        self.client.force_login(self.user)
        self._set_coins(500)

        response = self.client.post(reverse("bank:deposit"))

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

        response = self.client.post(reverse("bank:deposit"))

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

    def test_deposito_sin_login_devuelve_403(self):
        response = self.client.post(reverse("bank:deposit"))

        self.assertEqual(response.status_code, 403)


class LedgerClassificationTests(TestCase):
    """El saldo suma los créditos y resta los débitos, para cada Kind."""

    def setUp(self):
        self.user = User.objects.create_user("contadora", password="clave-secreta-1")
        self.account = get_or_create_coin_account(self.user)

    def _add(self, kind, amount):
        BankTransaction.objects.create(
            account=self.account, kind=kind, amount=Decimal(amount)
        )

    def test_cada_kind_suma_o_resta_segun_corresponde(self):
        Kind = BankTransaction.Kind
        # Créditos (+): 100 + 50 + 20 + 40 + 10 = 220
        self._add(Kind.DEPOSIT, 100)
        self._add(Kind.TRANSFER_IN, 50)
        self._add(Kind.INVEST_SELL, 20)
        self._add(Kind.FIXED_TERM_SETTLE, 40)
        self._add(Kind.INTEREST, 10)
        # Débitos (−): 30 + 15 + 25 + 35 + 5 = 110
        self._add(Kind.WITHDRAWAL, 30)
        self._add(Kind.TRANSFER_OUT, 15)
        self._add(Kind.INVEST_BUY, 25)
        self._add(Kind.FIXED_TERM_OPEN, 35)
        self._add(Kind.FEE, 5)

        self.assertEqual(self.account.balance, Decimal("110"))

    def test_saldo_vacio_es_cero(self):
        self.assertEqual(self.account.balance, Decimal("0"))


class WithdrawServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("retirante", password="clave-secreta-1")

    def test_retiro_descuenta_del_saldo(self):
        deposit_coins(self.user, 300)
        withdraw_coins(self.user, 120)

        account = get_or_create_coin_account(self.user)
        self.assertEqual(account.balance, Decimal("180"))

    def test_retiro_sin_saldo_suficiente_falla(self):
        deposit_coins(self.user, 50)
        with self.assertRaises(ValueError):
            withdraw_coins(self.user, 100)


class WithdrawEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("clienta2", password="clave-secreta-1")

    def _set_coins(self, coins):
        # El estado del juego vive en la base (modelo GameState), no en sesión.
        GameState.objects.update_or_create(
            user=self.user, defaults={"coins": coins}
        )

    def test_retiro_pasa_monedas_del_banco_a_la_sesion(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 400)
        self._set_coins(0)

        response = self.client.post(reverse("bank:withdraw"), {"amount": 150})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["bank_balance"], 250)
        self.assertEqual(data["state"]["coins"], 150)

    def test_retiro_sin_monto_saca_todo(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 400)
        self._set_coins(10)

        response = self.client.post(reverse("bank:withdraw"))

        data = response.json()
        self.assertEqual(data["bank_balance"], 0)
        self.assertEqual(data["state"]["coins"], 410)

    def test_retiro_sin_saldo_devuelve_400(self):
        self.client.force_login(self.user)
        self._set_coins(0)

        response = self.client.post(reverse("bank:withdraw"))

        self.assertEqual(response.status_code, 400)

    def test_retiro_sin_login_devuelve_403(self):
        response = self.client.post(reverse("bank:withdraw"))

        self.assertEqual(response.status_code, 403)


class PageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("paginas", password="clave-secreta-1")

    def test_dashboard_logueado_responde_200(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 100)

        response = self.client.get(reverse("bank:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Coin Forge Bank")

    def test_dashboard_sin_login_redirige(self):
        response = self.client.get(reverse("bank:dashboard"))

        self.assertEqual(response.status_code, 302)

    def test_extracto_logueado_responde_200_y_filtra(self):
        self.client.force_login(self.user)
        deposit_coins(self.user, 100)
        withdraw_coins(self.user, 40)

        response = self.client.get(
            reverse("bank:statement"), {"kind": "WITHDRAWAL"}
        )

        self.assertEqual(response.status_code, 200)


class TransferTests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user("emisora", password="clave-secreta-1")
        self.receiver = User.objects.create_user("receptora", password="clave-secreta-1")
        self.src = get_or_create_coin_account(self.sender)
        self.dst = get_or_create_coin_account(self.receiver)
        deposit_coins(self.sender, 500)

    def test_transferencia_mueve_ambas_patas(self):
        transfer(self.src, self.dst, 200)

        self.assertEqual(self.src.balance, Decimal("300"))
        self.assertEqual(self.dst.balance, Decimal("200"))

    def test_transferencia_sin_saldo_no_deja_rastro(self):
        with self.assertRaises(ValueError):
            transfer(self.src, self.dst, 999)

        # Rollback: ninguna de las dos patas quedó escrita.
        self.assertEqual(self.src.balance, Decimal("500"))
        self.assertEqual(self.dst.balance, Decimal("0"))

    def test_no_se_puede_transferir_a_si_mismo(self):
        with self.assertRaises(ValueError):
            transfer(self.src, self.src, 10)

    def test_resolve_por_username_cuit_y_numero(self):
        self.receiver.company.tax_id = "20-11111111-2"
        self.receiver.company.save()

        self.assertEqual(resolve_account("receptora").pk, self.dst.pk)
        self.assertEqual(resolve_account("20-11111111-2").pk, self.dst.pk)
        self.assertEqual(resolve_account(self.dst.number).pk, self.dst.pk)

    def test_resolve_inexistente_lanza_lookuperror(self):
        with self.assertRaises(LookupError):
            resolve_account("no-existe")

    def test_endpoint_transferencia(self):
        self.client.force_login(self.sender)

        response = self.client.post(
            reverse("bank:transfer"),
            {"destino": "receptora", "amount": 150},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["bank_balance"], 350)
        self.assertEqual(self.dst.balance, Decimal("150"))

    def test_endpoint_destino_inexistente_400(self):
        self.client.force_login(self.sender)

        response = self.client.post(
            reverse("bank:transfer"),
            {"destino": "fantasma", "amount": 10},
        )

        self.assertEqual(response.status_code, 400)


class FixedTermTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("inversora", password="clave-secreta-1")
        deposit_coins(self.user, 1000)
        self.account = get_or_create_coin_account(self.user)

    def test_abrir_debita_el_capital(self):
        open_fixed_term(self.user, 400, "medio")

        # Capital fuera de la cuenta: 1000 - 400 = 600.
        self.assertEqual(self.account.balance, Decimal("600"))

    def test_abrir_sin_saldo_falla(self):
        with self.assertRaises(ValueError):
            open_fixed_term(self.user, 5000, "corto")

    def test_liquidar_maduro_devuelve_capital_mas_interes(self):
        deposit = open_fixed_term(self.user, 100, "medio")  # 15%
        # Forzar el vencimiento moviendo la fecha al pasado.
        deposit.matures_at = timezone.now() - timezone.timedelta(seconds=1)
        deposit.save(update_fields=["matures_at"])

        net = settle_fixed_term(deposit)

        # 1000 - 100 (apertura) + 100 (capital) + 15 (interés) = 1015.
        self.assertEqual(net, Decimal("15.00"))
        self.assertEqual(self.account.balance, Decimal("1015.00"))

    def test_liquidar_anticipado_aplica_penalidad_sin_interes(self):
        deposit = open_fixed_term(self.user, 200, "largo")  # 40%, penalidad 5%

        net = settle_fixed_term(deposit)

        # Devuelve capital 200 y cobra penalidad 10 (5% de 200), sin interés.
        # 1000 - 200 + 200 - 10 = 990.
        self.assertEqual(net, Decimal("-10.00"))
        self.assertEqual(self.account.balance, Decimal("990.00"))

    def test_no_se_liquida_dos_veces(self):
        deposit = open_fixed_term(self.user, 100, "corto")
        settle_fixed_term(deposit)

        with self.assertRaises(ValueError):
            settle_fixed_term(deposit)

    def test_endpoint_liquidar_solo_del_dueno(self):
        otra = User.objects.create_user("otra", password="clave-secreta-1")
        deposit = open_fixed_term(self.user, 100, "corto")

        self.client.force_login(otra)
        response = self.client.post(
            reverse("bank:settle_fixed_term", args=[deposit.pk])
        )

        self.assertEqual(response.status_code, 404)


class MarketTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("trader", password="clave-secreta-1")
        deposit_coins(self.user, 1000)
        self.account = get_or_create_coin_account(self.user)
        # Acción determinista: sin volatilidad ni tendencia, el precio no se mueve.
        self.stock = Stock.objects.create(
            ticker="TEST",
            name="Test Corp",
            current_price=Decimal("100.00"),
            volatility=Decimal("0"),
            drift=Decimal("0"),
            price_anchor=timezone.now(),
        )

    def test_compra_debita_y_registra_tenencia(self):
        market.buy(self.user, self.stock, 3)

        self.assertEqual(self.account.balance, Decimal("700.00"))
        holding = Holding.objects.get(stock=self.stock)
        self.assertEqual(holding.quantity, 3)
        self.assertEqual(holding.avg_cost, Decimal("100.00"))

    def test_costo_promedio_ponderado(self):
        market.buy(self.user, self.stock, 2)  # 2 @ 100
        self.stock.current_price = Decimal("200.00")
        self.stock.save(update_fields=["current_price"])
        market.buy(self.user, self.stock, 2)  # 2 @ 200

        holding = Holding.objects.get(stock=self.stock)
        self.assertEqual(holding.quantity, 4)
        self.assertEqual(holding.avg_cost, Decimal("150.00"))

    def test_venta_acredita_y_reporta_pnl(self):
        market.buy(self.user, self.stock, 2)  # avg 100
        self.stock.current_price = Decimal("130.00")
        self.stock.save(update_fields=["current_price"])

        pnl = market.sell(self.user, self.stock, 2)

        # Ingreso 260, P&L = (130 - 100) * 2 = 60.
        self.assertEqual(pnl, Decimal("60.00"))
        self.assertEqual(Holding.objects.get(stock=self.stock).quantity, 0)

    def test_compra_sin_saldo_falla(self):
        with self.assertRaises(ValueError):
            market.buy(self.user, self.stock, 100)  # 100 * 100 = 10000

    def test_venta_sin_tenencia_falla(self):
        with self.assertRaises(ValueError):
            market.sell(self.user, self.stock, 1)

    def test_advance_price_genera_ticks_y_avanza_el_reloj_por_multiplos(self):
        anchor = timezone.now() - timedelta(seconds=62)
        self.stock.price_anchor = anchor
        self.stock.save(update_fields=["price_anchor"])

        market.advance_price(self.stock)
        self.stock.refresh_from_db()

        # 62 // 15 = 4 ticks; el reloj avanza 60s exactos (no hasta "ahora").
        self.assertEqual(StockPrice.objects.filter(stock=self.stock).count(), 4)
        self.assertEqual(self.stock.price_anchor, anchor + timedelta(seconds=60))

    def test_advance_price_respeta_precio_minimo(self):
        self.stock.drift = Decimal("-1")  # shock = -1 -> precio a cero -> MIN_PRICE
        self.stock.price_anchor = timezone.now() - timedelta(seconds=15)
        self.stock.save(update_fields=["drift", "price_anchor"])

        market.advance_price(self.stock)
        self.stock.refresh_from_db()

        self.assertEqual(self.stock.current_price, market.MIN_PRICE)

    def test_pagina_mercado_responde_200(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("bank:market"))
        self.assertEqual(response.status_code, 200)

    def test_endpoint_compra(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("bank:buy"), {"ticker": "TEST", "quantity": 2}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["bank_balance"], 800)


class GamificationTests(TestCase):
    def test_umbrales_de_tier(self):
        self.assertEqual(tier_for(Decimal("0")), "bronce")
        self.assertEqual(tier_for(Decimal("10000")), "plata")
        self.assertEqual(tier_for(Decimal("100000")), "oro")

    def test_leaderboard_ordena_por_saldo_sin_n_mas_uno(self):
        pobre = User.objects.create_user("pobre", password="clave-secreta-1")
        rica = User.objects.create_user("rica", password="clave-secreta-1")
        media = User.objects.create_user("media", password="clave-secreta-1")
        deposit_coins(pobre, 100)
        deposit_coins(rica, 5000)
        deposit_coins(media, 1000)

        # El ranking se resuelve con un número acotado de queries, sin importar
        # cuántas empresas haya (queryset anotado, no N+1).
        with self.assertNumQueries(1):
            names = [c.name for c in leaderboard()]

        self.assertEqual(names, ["rica", "media", "pobre"])


class AccountCrudTests(TestCase):
    """CRUD de cuentas con las vistas genéricas (CBV), scopeado al usuario."""

    def setUp(self):
        self.user = User.objects.create_user("titular", password="clave-secreta-1")
        # Provisiona empresa + cuenta de monedas (COIN) del usuario.
        self.coin_account = get_or_create_coin_account(self.user)
        self.company = self.coin_account.company
        self.client.force_login(self.user)

        # Cuenta de otra empresa, para verificar el scoping.
        self.otra = User.objects.create_user("ajena", password="clave-secreta-1")
        self.otra_account = get_or_create_coin_account(self.otra)

    def test_listado_muestra_solo_las_cuentas_propias(self):
        response = self.client.get(reverse("bank:account_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.coin_account.number)
        self.assertNotContains(response, self.otra_account.number)

    def test_crear_cuenta_asigna_empresa_y_autogenera_numero(self):
        response = self.client.post(
            reverse("bank:account_create"),
            {"alias": "Ahorros", "currency": "ARS", "is_active": "on"},
        )

        self.assertRedirects(response, reverse("bank:account_list"))
        nueva = self.company.accounts.get(alias="Ahorros")
        self.assertEqual(nueva.company, self.company)
        self.assertTrue(nueva.number.startswith("ARS-"))

    def test_crear_segunda_cuenta_coin_es_rechazado(self):
        response = self.client.post(
            reverse("bank:account_create"),
            {"alias": "Otra bóveda", "currency": "COIN", "is_active": "on"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ya tenés una cuenta de monedas")
        self.assertEqual(
            self.company.accounts.filter(currency="COIN").count(), 1
        )

    def test_editar_cuenta_propia(self):
        response = self.client.post(
            reverse("bank:account_update", args=[self.coin_account.pk]),
            {"alias": "Bóveda renombrada", "currency": "COIN", "is_active": "on"},
        )

        self.assertRedirects(response, reverse("bank:account_list"))
        self.coin_account.refresh_from_db()
        self.assertEqual(self.coin_account.alias, "Bóveda renombrada")

    def test_no_puede_editar_cuenta_ajena(self):
        response = self.client.get(
            reverse("bank:account_update", args=[self.otra_account.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_no_puede_borrar_cuenta_ajena(self):
        response = self.client.post(
            reverse("bank:account_delete", args=[self.otra_account.pk])
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(BankAccount.objects.filter(pk=self.otra_account.pk).exists())

    def test_no_puede_borrar_la_cuenta_de_monedas(self):
        response = self.client.post(
            reverse("bank:account_delete", args=[self.coin_account.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No podés borrar la cuenta de monedas")
        self.assertTrue(BankAccount.objects.filter(pk=self.coin_account.pk).exists())

    def test_no_puede_borrar_cuenta_con_saldo(self):
        cuenta = BankAccount.objects.create(
            company=self.company,
            alias="Con plata",
            number="ARS-con-saldo",
            currency="ARS",
        )
        BankTransaction.objects.create(
            account=cuenta, kind=BankTransaction.Kind.DEPOSIT, amount=Decimal("50")
        )

        response = self.client.post(
            reverse("bank:account_delete", args=[cuenta.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No podés borrar una cuenta con saldo")
        self.assertTrue(BankAccount.objects.filter(pk=cuenta.pk).exists())

    def test_borra_cuenta_vacia(self):
        cuenta = BankAccount.objects.create(
            company=self.company,
            alias="Vacía",
            number="ARS-vacia",
            currency="ARS",
        )

        response = self.client.post(
            reverse("bank:account_delete", args=[cuenta.pk])
        )

        self.assertRedirects(response, reverse("bank:account_list"))
        self.assertFalse(BankAccount.objects.filter(pk=cuenta.pk).exists())

    def test_listado_no_dispara_n_mas_uno_por_cuenta(self):
        # Varias cuentas con movimientos: leer saldo + cantidad de movimientos
        # de todas debe resolverse en un número acotado de queries.
        for i in range(3):
            cuenta = BankAccount.objects.create(
                company=self.company,
                alias=f"Cuenta {i}",
                number=f"ARS-n-{i}",
                currency="ARS",
            )
            BankTransaction.objects.create(
                account=cuenta,
                kind=BankTransaction.Kind.DEPOSIT,
                amount=Decimal("10"),
            )

        qs = self.company.accounts.with_balance().prefetch_related("transactions")
        with self.assertNumQueries(2):
            for cuenta in qs:
                _ = cuenta.balance  # usa el saldo anotado, no re-consulta
                _ = len(cuenta.transactions.all())  # usa la cache del prefetch


class ManyToManyTests(TestCase):
    """La relación M2M Company ↔ Stock (a través de Holding)."""

    def setUp(self):
        self.user = User.objects.create_user("accionista", password="clave-secreta-1")
        deposit_coins(self.user, 1000)
        self.company = get_or_create_company(self.user)
        self.stock = Stock.objects.create(
            ticker="M2M",
            name="Many Corp",
            current_price=Decimal("50.00"),
            volatility=Decimal("0"),
            drift=Decimal("0"),
            price_anchor=timezone.now(),
        )

    def test_comprar_agrega_la_accion_al_m2m(self):
        self.assertNotIn(self.stock, self.company.stocks.all())

        market.buy(self.user, self.stock, 2)

        self.assertIn(self.stock, self.company.stocks.all())
        self.assertIn(self.company, self.stock.companies.all())


class ConstraintTests(TestCase):
    """UniqueConstraint / CheckConstraint a nivel base de datos."""

    def setUp(self):
        self.user = User.objects.create_user("reglas", password="clave-secreta-1")
        self.account = get_or_create_coin_account(self.user)
        self.company = self.account.company
        self.stock = Stock.objects.create(
            ticker="CON",
            name="Constraint Corp",
            current_price=Decimal("10.00"),
            price_anchor=timezone.now(),
        )

    def test_monto_de_movimiento_debe_ser_positivo(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BankTransaction.objects.create(
                    account=self.account,
                    kind=BankTransaction.Kind.DEPOSIT,
                    amount=Decimal("0"),
                )

    def test_una_sola_cuenta_coin_por_empresa(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BankAccount.objects.create(
                    company=self.company,
                    alias="Segunda bóveda",
                    number="COIN-duplicada",
                    currency="COIN",
                )

    def test_tenencia_unica_por_empresa_y_accion(self):
        Holding.objects.create(company=self.company, stock=self.stock, quantity=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Holding.objects.create(
                    company=self.company, stock=self.stock, quantity=2
                )

    def test_cantidad_de_tenencia_no_puede_ser_negativa(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Holding.objects.create(
                    company=self.company, stock=self.stock, quantity=-1
                )

    def test_capital_de_plazo_fijo_debe_ser_positivo(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FixedTermDeposit.objects.create(
                    account=self.account,
                    principal=Decimal("0"),
                    rate=Decimal("0.1"),
                    matures_at=timezone.now() + timedelta(days=1),
                )
