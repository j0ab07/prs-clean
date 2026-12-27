from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from prs.models import GovernmentOfficial


class Command(BaseCommand):
    help = 'Gives an existing user the government role. Use it for the first official; they can appoint others.'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **options):
        user = User.objects.filter(username=options['username']).first()
        if user is None:
            raise CommandError(f"No user is called '{options['username']}'. Register the account first.")
        if GovernmentOfficial.objects.filter(user=user).exists():
            raise CommandError('That user is already a merchant or an official.')
        GovernmentOfficial.objects.create(user=user, role='government')
        self.stdout.write(self.style.SUCCESS(f'{user.username} is now a government official.'))
