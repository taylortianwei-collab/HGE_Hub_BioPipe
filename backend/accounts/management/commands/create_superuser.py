from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the default superuser account."

    DEFAULT_EMAIL = "admin@hge.com.au"
    DEFAULT_PASSWORD = "admin123"

    def handle(self, *args, **options):
        user_model = get_user_model()

        user, created = user_model.objects.get_or_create(
            email=self.DEFAULT_EMAIL,
            defaults={
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )

        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(self.DEFAULT_PASSWORD)
        user.save(update_fields=["password", "is_staff", "is_superuser", "is_active"])

        if created:
            self.stdout.write(self.style.SUCCESS(f"Superuser created: {self.DEFAULT_EMAIL}"))
        else:
            self.stdout.write(self.style.WARNING(f"Superuser updated: {self.DEFAULT_EMAIL}"))
