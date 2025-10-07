from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Permission


class Command(BaseCommand):
    help = 'Grant all permissions to staff users (like superusers)'

    def handle(self, *args, **options):
        staff_users = User.objects.filter(is_staff=True, is_superuser=False)

        if not staff_users:
            self.stdout.write(self.style.WARNING("No staff users found"))
            return

        # Get all available permissions
        all_permissions = Permission.objects.all()

        for user in staff_users:
            # Grant all permissions
            user.user_permissions.add(*all_permissions)

            self.stdout.write(self.style.SUCCESS(
                f"Granted all permissions to staff user: {user.username}"
            ))