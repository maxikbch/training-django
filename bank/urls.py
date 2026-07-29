from django.urls import path

from . import views

app_name = "bank"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("extracto/", views.statement, name="statement"),
    # CRUD de cuentas con vistas genéricas (CBV).
    path("cuentas/", views.AccountListView.as_view(), name="account_list"),
    path("cuentas/nueva/", views.AccountCreateView.as_view(), name="account_create"),
    path(
        "cuentas/<int:pk>/editar/",
        views.AccountUpdateView.as_view(),
        name="account_update",
    ),
    path(
        "cuentas/<int:pk>/borrar/",
        views.AccountDeleteView.as_view(),
        name="account_delete",
    ),
    path("deposit/", views.deposit, name="deposit"),
    path("withdraw/", views.withdraw, name="withdraw"),
    path("transfer/", views.transfer_view, name="transfer"),
    path("plazo-fijo/", views.open_deposit, name="open_fixed_term"),
    path(
        "plazo-fijo/<int:pk>/liquidar/",
        views.settle_deposit,
        name="settle_fixed_term",
    ),
    path("mercado/", views.market_page, name="market"),
    path("mercado/precios/", views.prices, name="prices"),
    path("mercado/comprar/", views.buy, name="buy"),
    path("mercado/vender/", views.sell, name="sell"),
]
