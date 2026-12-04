"""Serializers decide exactly which fields leave the server as JSON."""
from rest_framework import serializers

from .models import (
    Alert, Change, Comparison, DocumentVersion, Organisation, Project,
    ReviewDecision, User,
)


class OrganisationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = ["id", "name", "slug", "brand_color", "require_comment_on_approve"]


class UserSerializer(serializers.ModelSerializer):
    organisation = OrganisationSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "role", "organisation"]


class ProjectSerializer(serializers.ModelSerializer):
    # These two are added by the view with annotate()
    latest_version = serializers.IntegerField(read_only=True)
    pending_changes = serializers.IntegerField(read_only=True)

    class Meta:
        model = Project
        fields = ["id", "name", "created_at", "latest_version", "pending_changes"]


class DocumentVersionSerializer(serializers.ModelSerializer):
    """For lists: no document text, to keep the response small."""
    uploaded_by = serializers.CharField(source="uploaded_by.username", read_only=True)

    class Meta:
        model = DocumentVersion
        fields = ["id", "project", "version_number", "filename",
                  "uploaded_by", "uploaded_at"]


class DocumentVersionDetailSerializer(DocumentVersionSerializer):
    """For one version: includes the full text."""
    class Meta(DocumentVersionSerializer.Meta):
        fields = DocumentVersionSerializer.Meta.fields + ["content"]


class ComparisonSerializer(serializers.ModelSerializer):
    from_version = serializers.IntegerField(
        source="from_version.version_number", read_only=True)
    to_version = serializers.IntegerField(
        source="to_version.version_number", read_only=True)
    changes_count = serializers.IntegerField(source="changes.count", read_only=True)

    class Meta:
        model = Comparison
        fields = ["id", "project", "from_version", "to_version", "status",
                  "error_message", "changes_count", "created_at"]


class ReviewDecisionSerializer(serializers.ModelSerializer):
    reviewer = serializers.CharField(source="reviewer.username", read_only=True)

    class Meta:
        model = ReviewDecision
        fields = ["id", "reviewer", "decision", "comment", "decided_at"]


class ChangeSerializer(serializers.ModelSerializer):
    project_id = serializers.IntegerField(
        source="comparison.project_id", read_only=True)
    project_name = serializers.CharField(
        source="comparison.project.name", read_only=True)
    from_version = serializers.IntegerField(
        source="comparison.from_version.version_number", read_only=True)
    to_version = serializers.IntegerField(
        source="comparison.to_version.version_number", read_only=True)
    decisions = ReviewDecisionSerializer(many=True, read_only=True)

    class Meta:
        model = Change
        fields = [
            "id", "project_id", "project_name", "from_version", "to_version",
            "field_name", "old_value", "new_value",
            "evidence_old", "evidence_new",
            "affected_departments", "suggested_action", "confidence",
            "status", "created_at", "decisions",
        ]


class AlertSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(
        source="change.comparison.project.name", read_only=True)

    class Meta:
        model = Alert
        fields = ["id", "department", "message", "change", "project_name",
                  "created_at"]


class DecisionInputSerializer(serializers.Serializer):
    """Body of approve / reject."""
    comment = serializers.CharField(
        required=False, allow_blank=True, max_length=2000, trim_whitespace=True)
