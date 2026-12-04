from django.contrib.auth.models import AbstractUser
from django.db import models


# ---------------------------------------------------------------------------
# Shared choices
# ---------------------------------------------------------------------------

class Department(models.TextChoices):
    """Departments that can be affected by a change and receive alerts."""
    MARKETING = "marketing", "Marketing"
    SALES = "sales", "Sales"


# ---------------------------------------------------------------------------
# 1. Organisation  (the tenant: Alpha, Beta, ...)
# ---------------------------------------------------------------------------

class Organisation(models.Model):
    """One client company. Onboarding a new client = adding one row here."""
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    # Simple per-organisation configuration
    brand_color = models.CharField(max_length=7, default="#0F766E")
    require_comment_on_approve = models.BooleanField(default=False)

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# 2. User  (Django's user + organisation + role)
# ---------------------------------------------------------------------------

class User(AbstractUser):
    class Role(models.TextChoices):
        DESIGNER = "designer", "Designer"
        REVIEWER = "reviewer", "Reviewer"
        MARKETING = "marketing", "Marketing"
        SALES = "sales", "Sales"

    # null is allowed only so that `createsuperuser` works; every seeded
    # application user has an organisation and a role.
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="users",
        null=True, blank=True,
    )
    role = models.CharField(max_length=20, choices=Role.choices, blank=True)

    def __str__(self):
        return f"{self.username} ({self.role})"


# ---------------------------------------------------------------------------
# 3. Project
# ---------------------------------------------------------------------------

class Project(models.Model):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="projects"
    )
    name = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# 4. DocumentVersion  (one uploaded file; never overwritten)
# ---------------------------------------------------------------------------

class DocumentVersion(models.Model):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="document_versions"
    )
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField()
    filename = models.CharField(max_length=255)
    content = models.TextField()  # the extracted text of the file
    uploaded_by = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="uploads"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "version_number"],
                name="unique_version_per_project",
            )
        ]

    def __str__(self):
        return f"{self.project.name} v{self.version_number}"


# ---------------------------------------------------------------------------
# 5. Comparison  (one AI run between two versions)
# ---------------------------------------------------------------------------

class Comparison(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="comparisons"
    )
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="comparisons"
    )
    from_version = models.ForeignKey(
        DocumentVersion, on_delete=models.CASCADE, related_name="comparisons_as_old"
    )
    # One comparison per new version
    to_version = models.OneToOneField(
        DocumentVersion, on_delete=models.CASCADE, related_name="comparison"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    error_message = models.TextField(blank=True)  # shown next to "Retry"
    tokens_used = models.PositiveIntegerField(default=0)  # for cost notes
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.project.name} v{self.from_version.version_number}"
            f" -> v{self.to_version.version_number} ({self.status})"
        )


# ---------------------------------------------------------------------------
# 6. Change  (one difference found by the AI)
# ---------------------------------------------------------------------------

class Change(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class Confidence(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        UNCERTAIN = "uncertain", "Uncertain / inferred"

    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="changes"
    )
    comparison = models.ForeignKey(
        Comparison, on_delete=models.CASCADE, related_name="changes"
    )
    field_name = models.CharField(max_length=200)  # "Entrance facade"
    old_value = models.TextField(blank=True)  # "limestone"
    new_value = models.TextField(blank=True)  # "terracotta"
    evidence_old = models.TextField(blank=True)  # exact line from old version
    evidence_new = models.TextField(blank=True)  # exact line from new version
    affected_departments = models.JSONField(default=list)  # ["marketing", "sales"]
    suggested_action = models.TextField(blank=True)
    confidence = models.CharField(
        max_length=20, choices=Confidence.choices, default=Confidence.CONFIRMED
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.field_name}: {self.old_value} -> {self.new_value}"


# ---------------------------------------------------------------------------
# 7. ReviewDecision  (approval history; rows are only ever added)
# ---------------------------------------------------------------------------

class ReviewDecision(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    change = models.ForeignKey(
        Change, on_delete=models.CASCADE, related_name="decisions"
    )
    reviewer = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="decisions"
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    comment = models.TextField(blank=True)
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-decided_at"]

    def __str__(self):
        return f"{self.decision} by {self.reviewer.username}"


# ---------------------------------------------------------------------------
# 8. Alert  (in-app notification for one department)
# ---------------------------------------------------------------------------

class Alert(models.Model):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="alerts"
    )
    change = models.ForeignKey(
        Change, on_delete=models.CASCADE, related_name="alerts"
    )
    department = models.CharField(max_length=20, choices=Department.choices)
    message = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.department}] {self.message}"
