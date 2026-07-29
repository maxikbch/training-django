from django.contrib import admin

from .models import GameState


@admin.register(GameState)
class GameStateAdmin(admin.ModelAdmin):
    list_display = ("user", "coins", "coins_per_click", "generators", "last_collection")
    search_fields = ("user__username",)
