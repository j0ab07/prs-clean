# Models for prs app

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MaxLengthValidator, MinValueValidator
import uuid

from .fields import EncryptedCharField, lookup_hash, normalise

# Utility function to generate UUID
def generate_uuid():
    return str(uuid.uuid4())

# Individual model for user records
class Individual(models.Model):
    prs_id = models.CharField(
        max_length=50,
        primary_key=True,
        unique=True
    )
    national_identifier = EncryptedCharField(max_length=255, validators=[MaxLengthValidator(50)])
    identifier_lookup = models.CharField(max_length=64, unique=True, editable=False)  # Stops one person registering twice
    date_of_birth = models.DateField(null=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.prs_id:
            self.prs_id = generate_uuid()  # Use utility function for consistency
        self.national_identifier = normalise(self.national_identifier)
        self.identifier_lookup = lookup_hash(self.national_identifier)
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'individuals'

# User profile linking to Individual and Merchant
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    prs_id = models.ForeignKey(Individual, on_delete=models.SET_NULL, null=True, blank=True, related_name='user_profiles')
    merchant_id = models.ForeignKey('Merchant', on_delete=models.SET_NULL, null=True, blank=True, related_name='user_profiles')
    
    class Meta:
        db_table = 'user_profiles'

# Government official model
class GovernmentOfficial(models.Model):
    # Merchant accounts are marked here too, so 'role' decides what a user may do
    ROLE_CHOICES = [('government', 'Government'), ('merchant', 'Merchant')]

    official_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=False)
    role = models.CharField(max_length=50, null=False, choices=ROLE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'government_officials'

# Merchant model for business entities
class Merchant(models.Model):
    merchant_id = models.AutoField(primary_key=True)
    business_license = EncryptedCharField(max_length=255, validators=[MaxLengthValidator(50)])
    license_lookup = models.CharField(max_length=64, unique=True, editable=False)  # Stops duplicate licences
    name = models.CharField(max_length=100, null=False)
    address = models.CharField(max_length=255, null=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.business_license = normalise(self.business_license)
        self.license_lookup = lookup_hash(self.business_license)
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'merchants'

# Critical item model for restricted goods
class CriticalItem(models.Model):
    PERIOD_CHOICES = [('daily', 'Daily'), ('weekly', 'Weekly')]
    DAY_CHOICES = [(day, day) for day in (
        'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')]

    item_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, null=False)
    purchase_limit = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    limit_period = models.CharField(max_length=20, null=False, choices=PERIOD_CHOICES)
    allowed_purchase_day = models.CharField(max_length=20, null=True, blank=True, choices=DAY_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'critical_items'

# Merchant stock model for inventory
class MerchantStock(models.Model):
    stock_id = models.AutoField(primary_key=True)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name='stocks')
    item = models.ForeignKey(CriticalItem, on_delete=models.CASCADE, related_name='stocks')
    stock_level = models.PositiveIntegerField()
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'merchant_stock'
        constraints = [
            models.UniqueConstraint(fields=['merchant', 'item'], name='one_stock_row_per_item'),
        ]

# Purchase model for transactions
class Purchase(models.Model):
    purchase_id = models.AutoField(primary_key=True)
    prs_id = models.ForeignKey(Individual, on_delete=models.CASCADE, related_name='purchases')
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name='purchases')
    item = models.ForeignKey(CriticalItem, on_delete=models.CASCADE, related_name='purchases')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    purchase_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, null=True)

    class Meta:
        db_table = 'purchases'

# Vaccination record model
class VaccinationRecord(models.Model):
    record_id = models.AutoField(primary_key=True)
    prs_id = models.ForeignKey(Individual, on_delete=models.CASCADE, related_name='vaccination_records')
    vaccine_type = models.CharField(max_length=100, null=False)
    manufacturer = models.CharField(max_length=100, null=True)
    dose_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    batch_number = models.CharField(max_length=50, null=True)
    vaccination_date = models.DateField(null=False)
    administered_by = models.CharField(max_length=100, null=True)
    status = models.CharField(max_length=20, null=False, default='Completed',
                              choices=[('Completed', 'Completed'), ('Pending', 'Pending')])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'vaccination_records'

# Access log model for government actions
class AccessLog(models.Model):
    log_id = models.AutoField(primary_key=True)
    # The log entry and the name must outlive the official's account
    official = models.ForeignKey(GovernmentOfficial, on_delete=models.SET_NULL, null=True, related_name='access_logs')
    official_username = models.CharField(max_length=150, editable=False)
    action = models.CharField(max_length=100, null=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.official and not self.official_username:
            self.official_username = self.official.user.username
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'access_logs'
