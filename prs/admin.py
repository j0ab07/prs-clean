# Admin configuration for prs app

from django.contrib import admin
from .models import (Individual, GovernmentOfficial, Merchant, CriticalItem,
                     MerchantStock, Purchase, UserProfile, VaccinationRecord, AccessLog)

# Register models with Django admin interface
admin.site.register(GovernmentOfficial)
admin.site.register(CriticalItem)
admin.site.register(MerchantStock)
admin.site.register(UserProfile)
admin.site.register(VaccinationRecord)


# The admin site would show these decrypted, so the field is left out
@admin.register(Individual)
class IndividualAdmin(admin.ModelAdmin):
    exclude = ['national_identifier']

    def has_add_permission(self, request):
        return False


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    exclude = ['business_license']

    def has_add_permission(self, request):
        return False


# View only: editing here would skip the purchase rules or alter the audit trail
@admin.register(Purchase, AccessLog)
class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
