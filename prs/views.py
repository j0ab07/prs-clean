# Views for prs app API endpoints
#
# Access is checked in two steps:
#   1. RoleBasedPermission (permissions.py) decides which actions a role may use.
#   2. get_queryset below decides which records that user can reach. A record
#      outside it gives 404, so nobody can probe for other people's data.

from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from . import purchasing
from .models import (
    Individual, CriticalItem, Merchant, MerchantStock, Purchase,
    GovernmentOfficial, VaccinationRecord, AccessLog
)
from .permissions import RoleBasedPermission, get_profile, get_role
from .serializers import (
    IndividualSerializer, CriticalItemSerializer, MerchantSerializer,
    MerchantStockSerializer, PurchaseSerializer, VaccinationRecordSerializer,
    GovernmentOfficialSerializer, AccessLogSerializer, RegisterSerializer,
    UserProfileSerializer
)
from .throttles import IdentityThrottle, LoginThrottle, RegisterThrottle


# Login endpoint, limited to slow down password guessing
class LoginView(TokenObtainPairView):
    throttle_classes = [LoginThrottle]


# User registration endpoint
class RegisterView(APIView):
    authentication_classes = []  # Always anonymous, so a token cannot be used to skip the limit
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegisterThrottle]

    @extend_schema(request=RegisterSerializer, responses={201: RegisterSerializer})
    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'message': 'User registered successfully'}, status=status.HTTP_201_CREATED)


# View for user profile
class UserProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=UserProfileSerializer)
    def get(self, request):
        return Response(UserProfileSerializer(get_profile(request.user)).data)


# Shared behaviour: role check, all-or-nothing changes, and an audit log entry
# for every change made by a government official
class PRSViewSet(viewsets.ModelViewSet):
    permission_classes = [RoleBasedPermission]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    @property
    def role(self):
        return get_role(self.request.user)

    @property
    def profile(self):
        return get_profile(self.request.user)

    def log(self, verb, record):
        official = GovernmentOfficial.objects.filter(user=self.request.user, role='government').first()
        if official:
            AccessLog.objects.create(official=official, action=f'{verb} {type(record).__name__} {record.pk}')

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        self.log('Created', serializer.save())

    def perform_update(self, serializer):
        self.log('Updated', serializer.save())

    def perform_destroy(self, instance):
        self.log('Deleted', instance)  # Before deleting, while the record still has its ID
        instance.delete()


# Viewset for Individual model
class IndividualViewSet(PRSViewSet):
    queryset = Individual.objects.order_by('created_at')
    serializer_class = IndividualSerializer
    throttle_classes = [IdentityThrottle]

    def get_queryset(self):
        if self.role == 'government':
            return super().get_queryset()
        return super().get_queryset().filter(user_profiles__user=self.request.user)

    def perform_create(self, serializer):
        if self.role == 'government':
            return super().perform_create(serializer)
        profile = self.profile
        if profile.prs_id:
            raise PermissionDenied('You have already created an individual record. You cannot create another.')
        profile.prs_id = serializer.save()
        profile.save()


# Viewset for CriticalItem model
class CriticalItemViewSet(PRSViewSet):
    queryset = CriticalItem.objects.order_by('item_id')
    serializer_class = CriticalItemSerializer


# Viewset for Merchant model
class MerchantViewSet(PRSViewSet):
    queryset = Merchant.objects.order_by('merchant_id')
    serializer_class = MerchantSerializer
    throttle_classes = [IdentityThrottle]

    def get_queryset(self):
        if self.role == 'merchant':
            return super().get_queryset().filter(user_profiles__user=self.request.user)
        return super().get_queryset()  # Names and addresses are public; licences are not

    def perform_create(self, serializer):
        if self.role == 'government':
            return super().perform_create(serializer)
        profile = self.profile
        if profile.merchant_id:
            raise PermissionDenied('You have already created a merchant record. You cannot create another.')
        profile.merchant_id = serializer.save()
        profile.save()


# Viewset for MerchantStock model
class MerchantStockViewSet(PRSViewSet):
    queryset = MerchantStock.objects.order_by('stock_id')
    serializer_class = MerchantStockSerializer

    def get_queryset(self):
        if self.role == 'merchant':
            return super().get_queryset().filter(merchant__user_profiles__user=self.request.user)
        return super().get_queryset()  # Anyone can check where items are in stock

    def perform_create(self, serializer):
        if self.role == 'merchant' and serializer.validated_data['merchant'] != self.profile.merchant_id:
            raise PermissionDenied('You can only create stock records for your own merchant.')
        super().perform_create(serializer)


# Viewset for Purchase model
class PurchaseViewSet(PRSViewSet):
    queryset = Purchase.objects.order_by('purchase_id')
    serializer_class = PurchaseSerializer

    def get_queryset(self):
        role = self.role
        if role == 'government':
            return super().get_queryset()
        if role == 'merchant':
            return super().get_queryset().filter(merchant__user_profiles__user=self.request.user)
        return super().get_queryset().filter(prs_id__user_profiles__user=self.request.user)

    def perform_create(self, serializer):
        data = serializer.validated_data
        role = self.role
        if role == 'public' and data['prs_id'] != self.profile.prs_id:
            raise PermissionDenied('You can only buy using your own PRS ID.')
        if role == 'merchant' and data['merchant'] != self.profile.merchant_id:
            raise PermissionDenied('You can only record sales for your own merchant.')
        purchasing.record_sale(data['prs_id'], data['merchant'], data['item'], data['quantity'])
        super().perform_create(serializer)

    def perform_update(self, serializer):
        purchase = serializer.instance
        purchasing.change_sale(purchase, serializer.validated_data.get('quantity', purchase.quantity))
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        purchasing.cancel_sale(instance)
        super().perform_destroy(instance)


# Viewset for VaccinationRecord model
class VaccinationRecordViewSet(PRSViewSet):
    queryset = VaccinationRecord.objects.order_by('record_id')
    serializer_class = VaccinationRecordSerializer

    def get_queryset(self):
        if self.role == 'government':
            return super().get_queryset()
        return super().get_queryset().filter(prs_id__user_profiles__user=self.request.user)

    @action(detail=False, methods=['post'], url_path='upload')
    def upload_record(self, request):
        return self.create(request)

    def perform_create(self, serializer):
        if self.role == 'government':
            return super().perform_create(serializer)
        if serializer.validated_data['prs_id'] != self.profile.prs_id:
            raise PermissionDenied('You can only upload your own vaccination records.')
        serializer.save(status='Pending')  # An official has to confirm it


# Viewset for GovernmentOfficial model: appoint, list and remove officials
class GovernmentOfficialViewSet(PRSViewSet):
    queryset = GovernmentOfficial.objects.filter(role='government').select_related('user').order_by('official_id')
    serializer_class = GovernmentOfficialSerializer
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def perform_destroy(self, instance):
        if instance.user == self.request.user:
            raise ValidationError({'detail': 'You cannot remove your own government role.'})
        super().perform_destroy(instance)


# Viewset for AccessLog model. Read-only, so the audit trail cannot be edited.
class AccessLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AccessLog.objects.order_by('-log_id')
    serializer_class = AccessLogSerializer
    permission_classes = [RoleBasedPermission]
