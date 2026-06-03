from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, SiteFeedback

class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ['email', 'is_staff', 'is_active']
    ordering = ['email']
    
    # Overriding fieldsets to remove 'username'
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
        ('OTP info', {'fields': ('otp_code', 'otp_expiry')}),
    )
    
    # Overriding add_fieldsets for user creation
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password'),
        }),
    )

admin.site.register(CustomUser, CustomUserAdmin)


@admin.register(SiteFeedback)
class SiteFeedbackAdmin(admin.ModelAdmin):
    list_display = ('category', 'rating', 'email', 'user', 'created_at')
    list_filter = ('category', 'rating', 'created_at')
    search_fields = ('message', 'email', 'page_url')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
