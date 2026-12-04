"""
Creates the two demo organisations, their projects and the test accounts.
Safe to run many times: it never creates duplicates.

    python manage.py seed            create organisations, projects, users
    python manage.py seed --reset    also delete all uploaded documents,
                                     changes, decisions and alerts
                                     (a clean start before a demo)

The password for all test accounts comes from the SEED_USER_PASSWORD
environment variable, so no password lives in the code or the repository.
"""
import os

from django.core.management.base import BaseCommand, CommandError

from core.models import DocumentVersion, Organisation, Project, User

ORGANISATIONS = [
    {
        "name": "Alpha", "slug": "alpha", "brand_color": "#0F766E",
        "require_comment_on_approve": False,
        "project": "Cedar Heights",
        "users": [
            ("alpha_designer", User.Role.DESIGNER),
            ("alpha_reviewer", User.Role.REVIEWER),
            ("alpha_marketing", User.Role.MARKETING),
        ],
    },
    {
        "name": "Beta", "slug": "beta", "brand_color": "#7C3AED",
        "require_comment_on_approve": True,
        "project": "Maple Court",
        "users": [
            ("beta_reviewer", User.Role.REVIEWER),
        ],
    },
]


class Command(BaseCommand):
    help = "Create demo organisations (Alpha, Beta), projects and test users."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true",
            help="Delete all uploaded documents, changes, decisions and alerts.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            # Comparisons, changes, decisions and alerts are deleted with them.
            deleted, _ = DocumentVersion.objects.all().delete()
            self.stdout.write(f"  Reset: removed {deleted} rows of demo data.")

        password = os.environ.get("SEED_USER_PASSWORD")
        if not password:
            raise CommandError("Set SEED_USER_PASSWORD in backend/.env first.")

        for data in ORGANISATIONS:
            organisation, _ = Organisation.objects.update_or_create(
                slug=data["slug"],
                defaults={
                    "name": data["name"],
                    "brand_color": data["brand_color"],
                    "require_comment_on_approve": data["require_comment_on_approve"],
                },
            )
            Project.objects.get_or_create(
                organisation=organisation, name=data["project"]
            )
            for username, role in data["users"]:
                user, _ = User.objects.get_or_create(username=username)
                user.organisation = organisation
                user.role = role
                user.set_password(password)
                user.save()
                self.stdout.write(f"  {organisation.name}: {username} ({role})")

        self.stdout.write(self.style.SUCCESS("Seed complete."))
