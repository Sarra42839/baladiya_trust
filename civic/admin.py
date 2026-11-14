from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import StakeholderUser


@admin.register(StakeholderUser)
class StakeholderUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Baladiya-Trust", {"fields": ("role", "governorate", "wallet_address", "preferred_dialect", "voice_credits")}),
    )
    
# Register your models here.
