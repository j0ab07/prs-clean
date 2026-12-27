# Security and behaviour tests for the PRS API.
# Run with: python manage.py test

import base64
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import (
    AccessLog, CriticalItem, GovernmentOfficial, Individual, Merchant,
    MerchantStock, Purchase, UserProfile, VaccinationRecord
)

API = '/api/v1'
PASSWORD = 'Tr1cky-horse-battery'


@override_settings(SECURE_SSL_REDIRECT=False)
class PRSTestCase(APITestCase):
    """Two public users, two merchants and one government official."""

    @classmethod
    def setUpTestData(cls):
        # Built once per class: hashing passwords for every test is slow.
        cls.alice, cls.alice_ind = cls.make_public('alice', 'AB123456C')
        cls.bob, cls.bob_ind = cls.make_public('bob', 'ZY987654D')
        cls.shop, cls.shop_rec = cls.make_merchant('shop', 'LIC-10001')
        cls.rival, cls.rival_rec = cls.make_merchant('rival', 'LIC-20002')
        cls.gov = User.objects.create_user('gov', password=PASSWORD)
        UserProfile.objects.create(user=cls.gov)
        cls.official = GovernmentOfficial.objects.create(user=cls.gov, role='government')

        cls.masks = CriticalItem.objects.create(name='Masks', purchase_limit=5, limit_period='weekly')
        cls.stock = MerchantStock.objects.create(merchant=cls.shop_rec, item=cls.masks, stock_level=20)
        cls.bob_jab = VaccinationRecord.objects.create(
            prs_id=cls.bob_ind, vaccine_type='mRNA', dose_number=1, vaccination_date=date(2025, 1, 1))

    def setUp(self):
        cache.clear()  # Reset login and registration rate limits

    @staticmethod
    def make_public(name, identifier):
        user = User.objects.create_user(name, password=PASSWORD)
        person = Individual.objects.create(national_identifier=identifier, date_of_birth=date(1990, 1, 1))
        UserProfile.objects.create(user=user, prs_id=person)
        return user, person

    @staticmethod
    def make_merchant(name, licence):
        user = User.objects.create_user(name, password=PASSWORD)
        record = Merchant.objects.create(name=name, business_license=licence, address='1 High St')
        UserProfile.objects.create(user=user, merchant_id=record)
        GovernmentOfficial.objects.create(user=user, role='merchant')
        return user, record

    def as_user(self, user):
        self.client.force_authenticate(user)

    def buy(self, quantity=1, person=None, merchant=None, item=None):
        return self.client.post(f'{API}/purchases/', {
            'prs_id': (person or self.alice_ind).prs_id,
            'merchant': (merchant or self.shop_rec).merchant_id,
            'item': (item or self.masks).item_id,
            'quantity': quantity,
        }, format='json')


class RegistrationTests(PRSTestCase):
    def register(self, **data):
        return self.client.post(f'{API}/register/', {'username': 'newbie', 'password': PASSWORD, **data}, format='json')

    def test_public_and_merchant_can_register(self):
        self.assertEqual(self.register(role='public').status_code, 201)
        self.assertEqual(self.register(role='merchant', username='newshop').status_code, 201)

    def test_cannot_register_as_government(self):
        self.assertIn(self.register(role='government').status_code, (400, 403))
        self.assertFalse(User.objects.filter(username='newbie').exists())

    def test_weak_password_is_rejected(self):
        self.assertEqual(self.register(password='password').status_code, 400)

    def test_login_is_rate_limited(self):
        codes = [self.client.post('/api/token/', {'username': 'alice', 'password': 'wrong'}).status_code for _ in range(15)]
        self.assertEqual(codes[0], 401)
        self.assertEqual(codes[-1], 429)


    def test_faking_the_client_address_does_not_dodge_the_limit(self):
        codes = [self.client.post('/api/token/', {'username': 'alice', 'password': 'wrong'},
                                  headers={'X-Forwarded-For': f'10.0.0.{n}'}).status_code for n in range(15)]
        self.assertEqual(codes[-1], 429)

    def test_profile_reports_the_role(self):
        for user, role in ((self.alice, 'public'), (self.shop, 'merchant'), (self.gov, 'government')):
            self.as_user(user)
            self.assertEqual(self.client.get(f'{API}/user-profile/').data['role'], role)

    def test_first_official_is_made_from_the_command_line(self):
        call_command('make_official', 'alice', stdout=StringIO())
        self.assertEqual(GovernmentOfficial.objects.get(user=self.alice).role, 'government')
        with self.assertRaises(CommandError):
            call_command('make_official', 'nobody')


class PrivacyTests(PRSTestCase):
    def test_public_sees_only_own_individual_record(self):
        self.as_user(self.alice)
        ids = [r['prs_id'] for r in self.client.get(f'{API}/individuals/').data]
        self.assertEqual(ids, [self.alice_ind.prs_id])
        self.assertEqual(self.client.get(f'{API}/individuals/{self.bob_ind.prs_id}/').status_code, 404)

    def test_public_sees_only_own_vaccination_records(self):
        self.as_user(self.alice)
        self.assertEqual(self.client.get(f'{API}/vaccination-records/').data, [])
        self.assertEqual(self.client.get(f'{API}/vaccination-records/{self.bob_jab.record_id}/').status_code, 404)

    def test_no_password_hashes_in_officials_api(self):
        self.as_user(self.gov)
        response = self.client.get(f'{API}/government-officials/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('pbkdf2_', response.content.decode())
        self.assertNotIn('password', response.content.decode())

    def test_identifiers_and_licences_are_never_returned_in_full(self):
        for user in (self.alice, self.gov):
            self.as_user(user)
            body = self.client.get(f'{API}/individuals/').content.decode()
            self.assertNotIn('AB123456C', body)
            self.assertNotIn('pbkdf2_', body)
        self.as_user(self.alice)
        body = self.client.get(f'{API}/merchants/').content.decode()
        self.assertNotIn('LIC-', body)
        self.assertNotIn('pbkdf2_', body)

    def test_merchant_cannot_read_people_or_health_data(self):
        self.as_user(self.shop)
        for path in ('individuals', 'vaccination-records', 'government-officials', 'access-logs'):
            self.assertEqual(self.client.get(f'{API}/{path}/').status_code, 403, path)

    def test_anonymous_is_refused_everywhere(self):
        for path in ('individuals', 'critical-items', 'merchants', 'merchant-stock', 'purchases',
                     'vaccination-records', 'government-officials', 'access-logs', 'user-profile'):
            self.assertEqual(self.client.get(f'{API}/{path}/').status_code, 401, path)


class IdentityTests(PRSTestCase):
    def test_same_identifier_cannot_be_registered_twice(self):
        # A second record for one person would double their purchase limits.
        newcomer = User.objects.create_user('sneaky', password=PASSWORD)
        UserProfile.objects.create(user=newcomer)
        self.as_user(newcomer)
        for spelling in ('AB123456C', 'ab 12 34 56 c'):
            response = self.client.post(f'{API}/individuals/', {
                'national_identifier': spelling, 'date_of_birth': '1990-01-01'}, format='json')
            self.assertEqual(response.status_code, 400, spelling)

    def test_public_cannot_swap_their_identifier(self):
        self.as_user(self.alice)
        response = self.client.patch(f'{API}/individuals/{self.alice_ind.prs_id}/', {
            'national_identifier': 'QQ111111A'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_public_can_correct_own_date_of_birth_but_not_someone_elses(self):
        self.as_user(self.alice)
        ok = self.client.patch(f'{API}/individuals/{self.alice_ind.prs_id}/', {'date_of_birth': '1991-02-03'}, format='json')
        self.assertEqual(ok.status_code, 200)
        other = self.client.patch(f'{API}/individuals/{self.bob_ind.prs_id}/', {'date_of_birth': '1991-02-03'}, format='json')
        self.assertIn(other.status_code, (403, 404))

    def test_identifier_is_encrypted_at_rest_and_readable_by_the_app(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT national_identifier FROM individuals WHERE prs_id = %s', [self.alice_ind.prs_id])
            stored = cursor.fetchone()[0]
        self.assertNotIn('AB123456C', stored)
        self.assertFalse(stored.startswith('pbkdf2_'))
        self.assertEqual(Individual.objects.get(prs_id=self.alice_ind.prs_id).national_identifier, 'AB123456C')


    def test_tampered_ciphertext_is_detected(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT national_identifier FROM individuals WHERE prs_id = %s', [self.alice_ind.prs_id])
            raw = bytearray(base64.b64decode(cursor.fetchone()[0]))
            raw[-1] ^= 1
            cursor.execute('UPDATE individuals SET national_identifier = %s WHERE prs_id = %s',
                           [base64.b64encode(bytes(raw)).decode(), self.alice_ind.prs_id])
        with self.assertRaises(ValueError):
            Individual.objects.get(prs_id=self.alice_ind.prs_id)

    def test_guessing_registered_identifiers_is_rate_limited(self):
        newcomer = User.objects.create_user('guesser', password=PASSWORD)
        self.as_user(newcomer)
        codes = [self.client.post(f'{API}/individuals/', {
            'national_identifier': 'AB123456C', 'date_of_birth': '1990-01-01'}, format='json').status_code for _ in range(21)]
        self.assertEqual(codes[0], 400)
        self.assertEqual(codes[-1], 429)


class PurchaseTests(PRSTestCase):
    def test_purchase_reduces_stock(self):
        self.as_user(self.alice)
        self.assertEqual(self.buy(3).status_code, 201)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.stock_level, 17)

    def test_cannot_buy_as_someone_else(self):
        self.as_user(self.alice)
        self.assertEqual(self.buy(1, person=self.bob_ind).status_code, 403)
        self.assertFalse(Purchase.objects.exists())

    def test_weekly_limit_is_enforced(self):
        self.as_user(self.alice)
        self.assertEqual(self.buy(5).status_code, 201)
        self.assertEqual(self.buy(1).status_code, 400)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.stock_level, 15)  # The refused sale changed nothing

    def test_negative_or_zero_quantity_cannot_reset_the_limit(self):
        self.as_user(self.alice)
        self.assertEqual(self.buy(5).status_code, 201)
        self.assertEqual(self.buy(-5).status_code, 400)
        self.assertEqual(self.buy(0).status_code, 400)

    def test_cannot_buy_more_than_is_in_stock(self):
        self.stock.stock_level = 2
        self.stock.save()
        self.as_user(self.alice)
        self.assertEqual(self.buy(3).status_code, 400)
        self.assertEqual(self.buy(1, merchant=self.rival_rec).status_code, 400)  # Not stocked there

    def test_item_only_sold_on_its_allowed_day(self):
        today = timezone.now()
        self.masks.allowed_purchase_day = (today + timedelta(days=1)).strftime('%A')
        self.masks.save()
        self.as_user(self.alice)
        self.assertEqual(self.buy(1).status_code, 400)
        self.masks.allowed_purchase_day = today.strftime('%A')
        self.masks.save()
        self.assertEqual(self.buy(1).status_code, 201)

    def test_merchant_sells_only_from_own_shop(self):
        self.as_user(self.shop)
        self.assertEqual(self.buy(1).status_code, 201)
        self.as_user(self.rival)
        self.assertEqual(self.buy(1).status_code, 403)

    def test_merchant_cannot_edit_a_sale_past_the_limit_or_onto_someone_else(self):
        self.as_user(self.shop)
        self.buy(1)
        url = f'{API}/purchases/{Purchase.objects.get().purchase_id}/'
        self.assertEqual(self.client.patch(url, {'quantity': 6}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'prs_id': self.bob_ind.prs_id}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'quantity': 4}, format='json').status_code, 200)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.stock_level, 16)

    def test_deleting_a_sale_returns_the_stock(self):
        self.as_user(self.shop)
        self.buy(3)
        url = f'{API}/purchases/{Purchase.objects.get().purchase_id}/'
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.as_user(self.gov)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.stock_level, 20)

    def test_users_see_only_their_own_purchases(self):
        self.as_user(self.alice)
        self.buy(1)
        for user, expected in ((self.alice, 1), (self.bob, 0), (self.shop, 1), (self.rival, 0), (self.gov, 1)):
            self.as_user(user)
            self.assertEqual(len(self.client.get(f'{API}/purchases/').data), expected, user.username)


class MerchantTests(PRSTestCase):
    def test_government_can_create_a_merchant(self):
        self.as_user(self.gov)
        response = self.client.post(f'{API}/merchants/', {
            'name': 'Corner Shop', 'business_license': 'LIC-30003', 'address': '2 High St'}, format='json')
        self.assertEqual(response.status_code, 201)

    def test_duplicate_licence_is_rejected(self):
        self.as_user(self.gov)
        response = self.client.post(f'{API}/merchants/', {
            'name': 'Copycat', 'business_license': 'LIC-10001', 'address': '3 High St'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_registered_merchant_adds_own_details_once(self):
        self.client.post(f'{API}/register/', {'username': 'fresh', 'password': PASSWORD, 'role': 'merchant'}, format='json')
        self.as_user(User.objects.get(username='fresh'))
        details = {'name': 'Fresh', 'business_license': 'LIC-40004', 'address': '4 High St'}
        self.assertEqual(self.client.post(f'{API}/merchants/', details, format='json').status_code, 201)
        details['business_license'] = 'LIC-50005'
        self.assertEqual(self.client.post(f'{API}/merchants/', details, format='json').status_code, 403)

    def test_merchant_cannot_touch_another_merchants_records(self):
        self.as_user(self.rival)
        stock_url = f'{API}/merchant-stock/{self.stock.stock_id}/'
        self.assertIn(self.client.patch(stock_url, {'stock_level': 0}, format='json').status_code, (403, 404))
        self.assertIn(self.client.patch(f'{API}/merchants/{self.shop_rec.merchant_id}/', {'name': 'x'}, format='json').status_code, (403, 404))
        milk = CriticalItem.objects.create(name='Milk', purchase_limit=2, limit_period='daily')
        self.assertEqual(self.client.post(f'{API}/merchant-stock/', {
            'merchant': self.shop_rec.merchant_id, 'item': milk.item_id, 'stock_level': 9}, format='json').status_code, 403)

    def test_merchant_cannot_move_stock_into_another_shop_or_go_negative(self):
        self.as_user(self.shop)
        url = f'{API}/merchant-stock/{self.stock.stock_id}/'
        self.assertEqual(self.client.patch(url, {'merchant': self.rival_rec.merchant_id}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'stock_level': -1}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'stock_level': 50}, format='json').status_code, 200)

    def test_only_government_manages_critical_items(self):
        item = {'name': 'Milk', 'purchase_limit': 2, 'limit_period': 'daily'}
        for user, code in ((self.alice, 403), (self.shop, 403), (self.gov, 201)):
            self.as_user(user)
            self.assertEqual(self.client.post(f'{API}/critical-items/', item, format='json').status_code, code)

    def test_unknown_limit_period_is_rejected(self):
        # An unrecognised period used to mean "no limit at all".
        self.as_user(self.gov)
        response = self.client.post(f'{API}/critical-items/', {
            'name': 'Gel', 'purchase_limit': 2, 'limit_period': 'monthly'}, format='json')
        self.assertEqual(response.status_code, 400)


class VaccinationTests(PRSTestCase):
    def upload(self, person, **extra):
        return self.client.post(f'{API}/vaccination-records/upload/', {
            'prs_id': person.prs_id, 'vaccine_type': 'mRNA', 'dose_number': 1,
            'vaccination_date': '2025-01-01', **extra}, format='json')

    def test_public_uploads_own_record_as_pending(self):
        self.as_user(self.alice)
        self.assertEqual(self.upload(self.alice_ind, status='Completed').status_code, 201)
        self.assertEqual(VaccinationRecord.objects.get(prs_id=self.alice_ind).status, 'Pending')

    def test_public_cannot_upload_for_someone_else(self):
        self.as_user(self.alice)
        self.assertEqual(self.upload(self.bob_ind).status_code, 403)

    def test_official_can_confirm_a_record(self):
        self.as_user(self.gov)
        response = self.client.patch(f'{API}/vaccination-records/{self.bob_jab.record_id}/', {'status': 'Completed'}, format='json')
        self.assertEqual(response.status_code, 200)


class OfficialAndAuditTests(PRSTestCase):
    def test_merchant_cannot_create_officials(self):
        self.as_user(self.shop)
        self.assertEqual(self.client.post(f'{API}/government-officials/', {'username': 'alice'}, format='json').status_code, 403)

    def test_official_can_appoint_and_revoke_another_official(self):
        carol = User.objects.create_user('carol', password=PASSWORD)
        self.as_user(self.gov)
        response = self.client.post(f'{API}/government-officials/', {'username': 'carol'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.as_user(carol)
        self.assertEqual(self.client.get(f'{API}/access-logs/').status_code, 200)
        self.as_user(self.gov)
        self.assertEqual(self.client.delete(f"{API}/government-officials/{response.data['official_id']}/").status_code, 204)

    def test_audit_log_cannot_be_forged_or_erased(self):
        self.as_user(self.gov)
        entry = AccessLog.objects.create(official=self.official, action='Something')
        forged = {'official': self.official.official_id, 'action': 'Fake'}
        self.assertIn(self.client.post(f'{API}/access-logs/', forged, format='json').status_code, (403, 405))
        self.assertIn(self.client.patch(f'{API}/access-logs/{entry.log_id}/', {'action': 'x'}, format='json').status_code, (403, 405))
        self.assertIn(self.client.delete(f'{API}/access-logs/{entry.log_id}/').status_code, (403, 405))

    def test_audit_log_survives_removal_of_the_official(self):
        AccessLog.objects.create(official=self.official, action='Something')
        self.official.delete()
        self.assertEqual(AccessLog.objects.count(), 1)

    def test_official_cannot_remove_own_role(self):
        self.as_user(self.gov)
        self.assertEqual(self.client.delete(f'{API}/government-officials/{self.official.official_id}/').status_code, 400)

    def test_admin_site_never_shows_identifiers_or_licences(self):
        boss = User.objects.create_superuser('boss', password=PASSWORD)
        self.client.force_login(boss)
        for url, secret in ((f'/admin/prs/individual/{self.alice_ind.prs_id}/change/', 'AB123456C'),
                            (f'/admin/prs/merchant/{self.shop_rec.merchant_id}/change/', 'LIC10001')):
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200)
            self.assertNotIn(secret, page.content.decode())

    def test_government_changes_are_logged_with_the_right_id(self):
        self.as_user(self.gov)
        self.client.delete(f'{API}/individuals/{self.bob_ind.prs_id}/')
        self.client.patch(f'{API}/critical-items/{self.masks.item_id}/', {'purchase_limit': 9}, format='json')
        actions = list(AccessLog.objects.order_by('log_id').values_list('action', flat=True))
        self.assertEqual(len(actions), 2)
        self.assertIn(self.bob_ind.prs_id, actions[0])
