from django.urls import path

from . import views

app_name = "clicker"

urlpatterns = [
    path("", views.index, name="index"),
    path("click/", views.click, name="click"),
    path("buy-click-upgrade/", views.buy_click_upgrade, name="buy_click_upgrade"),
    path("buy-generator/", views.buy_generator, name="buy_generator"),
    path("collect/", views.collect_generators, name="collect_generators"),
    path("reset/", views.reset_game, name="reset_game"),
]
