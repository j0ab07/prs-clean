# Serializers for prs app models

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from .fields import lookup_hash, mask, normalise
from .models import (
    Individual, CriticalItem, Merchant, MerchantStock, Purchase,
    GovernmentOfficial, VaccinationRecord, AccessLog, UserProfile
)
from .permissions import get_role


def check_secret(serializer, value, field, lookup_field, label):
    """Shared checks for national identifiers and business licences."""
    value = normalise(value)
    if len(value) < 5:
        raise serializers.ValidationError(f'{label} must have at least 5 letters or digits.')
    current = serializer.instance
    if current and value == getattr(current, field):
        return value
    if current and get_role(serializer.context['request'].user) != 'government':
        raise serializers.ValidationError(f'Only a government official can change a {label.lower()}.')
    if type(serializer).Meta.model.objects.filter(**{lookup_field: lookup_hash(value)}).exists():
        raise serializers.ValidationError(f'This {label.lower()} is already registered.')
    return value


# Rejects attempts to move an existing record to another person, merchant or item
class FixedFieldsMixin:
    def validate(self, attrs):
        for name in self.Meta.fixed_fields:
            if self.instance and name in attrs and attrs[name] != getattr(self.instance, name):
                raise serializers.ValidationError({name: 'This cannot be changed on an existing record.'})
        return super().validate(attrs)


# Serializer for new accounts. Government accounts are appointed, never self-registered.
class RegisterSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=['public', 'merchant'], default='public', write_only=True, error_messages={
        'invalid_choice': 'Role must be public or merchant. Government accounts are set up by an official.'
    })

    class Meta:
        model = User
        fields = ['username', 'password', 'role']
        extra_kwargs = {'password': {'write_only': True}}

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Username already exists')
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs['password'], user=User(username=attrs['username']))
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': error.messages})
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(validated_data['username'], password=validated_data['password'])
        UserProfile.objects.create(user=user)
        if validated_data['role'] == 'merchant':
            GovernmentOfficial.objects.create(user=user, role='merchant')
        return user


# Serializer for Individual model
class IndividualSerializer(serializers.ModelSerializer):
    class Meta:
        model = Individual
        fields = ['prs_id', 'national_identifier', 'date_of_birth', 'created_at']
        read_only_fields = ['prs_id', 'created_at']

    def validate_national_identifier(self, value):
        return check_secret(self, value, 'national_identifier', 'identifier_lookup', 'National identifier')

    def validate_date_of_birth(self, value):
        if value > timezone.now().date():
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['national_identifier'] = mask(instance.national_identifier)
        return data


# Serializer for UserProfile model
class UserProfileSerializer(serializers.ModelSerializer):
    prs_id = serializers.CharField(source='prs_id.prs_id', read_only=True, default=None)
    merchant_id = serializers.IntegerField(source='merchant_id.merchant_id', read_only=True, default=None)
    role = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ['prs_id', 'merchant_id', 'role']

    def get_role(self, profile) -> str:
        return get_role(profile.user)


# Serializer for CriticalItem model
class CriticalItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CriticalItem
        fields = ['item_id', 'name', 'purchase_limit', 'limit_period', 'allowed_purchase_day']
        read_only_fields = ['item_id']


# Serializer for Merchant model
class MerchantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Merchant
        fields = ['merchant_id', 'business_license', 'name', 'address', 'created_at']
        read_only_fields = ['merchant_id', 'created_at']

    def validate_business_license(self, value):
        return check_secret(self, value, 'business_license', 'license_lookup', 'Business licence')

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if get_role(self.context['request'].user) == 'public':
            del data['business_license']
        else:
            data['business_license'] = mask(instance.business_license)
        return data


# Serializer for MerchantStock model
class MerchantStockSerializer(FixedFieldsMixin, serializers.ModelSerializer):
    merchant = serializers.PrimaryKeyRelatedField(
        queryset=Merchant.objects.all(),
        error_messages={
            'does_not_exist': 'Merchant with ID {pk_value} does not exist.',
            'incorrect_type': 'Merchant ID must be a valid integer.'
        }
    )
    item = serializers.PrimaryKeyRelatedField(
        queryset=CriticalItem.objects.all(),
        error_messages={
            'does_not_exist': 'Critical Item with ID {pk_value} does not exist.',
            'incorrect_type': 'Item ID must be a valid integer.'
        }
    )

    class Meta:
        model = MerchantStock
        fields = ['stock_id', 'merchant', 'item', 'stock_level', 'last_updated']
        read_only_fields = ['stock_id', 'last_updated']
        fixed_fields = ['merchant', 'item']


# Serializer for Purchase model
class PurchaseSerializer(FixedFieldsMixin, serializers.ModelSerializer):
    class Meta:
        model = Purchase
        fields = ['purchase_id', 'prs_id', 'merchant', 'item', 'quantity', 'purchase_date']
        read_only_fields = ['purchase_id', 'purchase_date']
        fixed_fields = ['prs_id', 'merchant', 'item']


# Serializer for VaccinationRecord model
class VaccinationRecordSerializer(FixedFieldsMixin, serializers.ModelSerializer):
    class Meta:
        model = VaccinationRecord
        fields = ['record_id', 'prs_id', 'vaccine_type', 'manufacturer', 'dose_number', 'batch_number', 'vaccination_date', 'administered_by', 'status']
        read_only_fields = ['record_id']
        fixed_fields = ['prs_id']


# Serializer for GovernmentOfficial model. Send the username of an existing user to appoint them.
class GovernmentOfficialSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username')

    class Meta:
        model = GovernmentOfficial
        fields = ['official_id', 'username', 'role', 'created_at']
        read_only_fields = ['official_id', 'role', 'created_at']

    def validate_username(self, value):
        user = User.objects.filter(username=value).first()
        if user is None:
            raise serializers.ValidationError('No user has that username.')
        if GovernmentOfficial.objects.filter(user=user).exists():
            raise serializers.ValidationError('That user is already a merchant or an official.')
        return value

    def create(self, validated_data):
        user = User.objects.get(username=validated_data['user']['username'])
        return GovernmentOfficial.objects.create(user=user, role='government')


# Serializer for AccessLog model
class AccessLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccessLog
        fields = ['log_id', 'official', 'official_username', 'action', 'timestamp']
        read_only_fields = fields
