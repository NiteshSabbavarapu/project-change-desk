"""
All API endpoints.

Two walls protect every endpoint:
  1. Organisation wall - OrgScopedMixin.org_queryset() only ever returns
     rows of the logged-in user's organisation. Another organisation's
     record simply "does not exist" (404).
  2. Role wall - permission classes (IsDesigner / IsReviewer) -> 403.
"""
from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import (
    Alert, Change, Comparison, Department, DocumentVersion, Project,
    ReviewDecision, User,
)
from .permissions import IsDesigner, IsOrgMember, IsReviewer
from .serializers import (
    AlertSerializer, ChangeSerializer, ComparisonSerializer,
    DecisionInputSerializer, DocumentVersionDetailSerializer,
    DocumentVersionSerializer, ProjectSerializer, UserSerializer,
)
from .services import DocumentError, extract_text, run_comparison


# ---------------------------------------------------------------------------
# The organisation wall
# ---------------------------------------------------------------------------

class OrgScopedMixin:
    """Every data view uses this. It is the single place isolation lives."""
    permission_classes = [IsOrgMember]

    def org_queryset(self, model):
        return model.objects.filter(organisation=self.request.user.organisation)

    def get_project(self, project_id):
        return get_object_or_404(self.org_queryset(Project), pk=project_id)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"          # limits password guessing

    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {"detail": "Wrong username or password."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

class ProjectListView(OrgScopedMixin, APIView):
    def get_queryset(self):
        return self.org_queryset(Project).annotate(
            latest_version=Max("versions__version_number"),
            pending_changes=Count(
                "comparisons__changes",
                filter=Q(comparisons__changes__status=Change.Status.PENDING),
                distinct=True,
            ),
        ).order_by("name")

    def get(self, request):
        return Response(ProjectSerializer(self.get_queryset(), many=True).data)


class ProjectDetailView(ProjectListView):
    def get(self, request, project_id):
        project = get_object_or_404(self.get_queryset(), pk=project_id)
        return Response(ProjectSerializer(project).data)


# ---------------------------------------------------------------------------
# Document versions
# ---------------------------------------------------------------------------

class VersionListView(OrgScopedMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        # Anyone in the organisation can read; only designers can upload.
        if self.request.method == "POST":
            return [IsDesigner()]
        return [IsOrgMember()]

    def get(self, request, project_id):
        project = self.get_project(project_id)
        versions = project.versions.select_related("uploaded_by")
        return Response(DocumentVersionSerializer(versions, many=True).data)

    def post(self, request, project_id):
        project = self.get_project(project_id)

        # 1. Validate the file. Nothing is saved if it is bad.
        try:
            text = extract_text(request.FILES.get("file"))
        except DocumentError as error:
            return Response(
                {"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST
            )

        # 2. Save the new version (and a pending comparison) together.
        #    The project row is locked so two uploads at the same moment
        #    cannot both get the same version number.
        with transaction.atomic():
            Project.objects.select_for_update().get(pk=project.pk)
            previous = project.versions.order_by("-version_number").first()
            version = DocumentVersion.objects.create(
                organisation=project.organisation,
                project=project,
                version_number=(previous.version_number + 1) if previous else 1,
                filename=request.FILES["file"].name[:255],
                content=text,
                uploaded_by=request.user,
            )
            comparison = None
            if previous:
                comparison = Comparison.objects.create(
                    organisation=project.organisation,
                    project=project,
                    from_version=previous,
                    to_version=version,
                )

        # 3. Call the AI AFTER the save. If the AI fails, the upload is
        #    still safe and the comparison is marked "failed" for retry.
        if comparison:
            run_comparison(comparison)

        return Response(
            {
                "version": DocumentVersionSerializer(version).data,
                "comparison": (
                    ComparisonSerializer(comparison).data if comparison else None
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class VersionDetailView(OrgScopedMixin, APIView):
    def get(self, request, version_id):
        version = get_object_or_404(
            self.org_queryset(DocumentVersion).select_related("uploaded_by"),
            pk=version_id,
        )
        return Response(DocumentVersionDetailSerializer(version).data)


# ---------------------------------------------------------------------------
# Comparisons
# ---------------------------------------------------------------------------

class ComparisonListView(OrgScopedMixin, APIView):
    def get(self, request, project_id):
        project = self.get_project(project_id)
        comparisons = project.comparisons.select_related(
            "from_version", "to_version"
        )
        return Response(ComparisonSerializer(comparisons, many=True).data)


class ComparisonRetryView(OrgScopedMixin, APIView):
    permission_classes = [IsDesigner]

    def post(self, request, comparison_id):
        comparison = get_object_or_404(
            self.org_queryset(Comparison).select_related(
                "from_version", "to_version"
            ),
            pk=comparison_id,
        )
        if comparison.status == Comparison.Status.COMPLETED:
            return Response(
                {"detail": "This comparison already completed."},
                status=status.HTTP_409_CONFLICT,
            )
        run_comparison(comparison)
        return Response(ComparisonSerializer(comparison).data)


# ---------------------------------------------------------------------------
# Changes
# ---------------------------------------------------------------------------

DEPARTMENT_ROLES = (User.Role.MARKETING, User.Role.SALES)


class ChangeQuerysetMixin(OrgScopedMixin):
    def get_queryset(self):
        queryset = self.org_queryset(Change).select_related(
            "comparison__project",
            "comparison__from_version",
            "comparison__to_version",
        ).prefetch_related("decisions__reviewer")

        # Marketing / Sales may only ever see approved changes,
        # whatever they put in the URL.
        if self.request.user.role in DEPARTMENT_ROLES:
            queryset = queryset.filter(status=Change.Status.APPROVED)
        return queryset


class ChangeListView(ChangeQuerysetMixin, APIView):
    def get(self, request):
        queryset = self.get_queryset()

        wanted_status = request.query_params.get("status")
        if wanted_status:
            if wanted_status not in Change.Status.values:
                return Response(
                    {"detail": "status must be pending, approved or rejected."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(status=wanted_status)

        project_id = request.query_params.get("project")
        if project_id:
            if not project_id.isdigit():
                return Response(
                    {"detail": "project must be a number."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(comparison__project_id=project_id)

        return Response(ChangeSerializer(queryset.order_by("-id"), many=True).data)


class ChangeDetailView(ChangeQuerysetMixin, APIView):
    def get(self, request, change_id):
        change = get_object_or_404(self.get_queryset(), pk=change_id)
        return Response(ChangeSerializer(change).data)


class ChangeDecisionView(ChangeQuerysetMixin, APIView):
    """Shared code for approve and reject. Reviewers only."""
    permission_classes = [IsReviewer]
    decision = None   # set by the two subclasses below

    def post(self, request, change_id):
        body = DecisionInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        comment = body.validated_data.get("comment", "")
        organisation = request.user.organisation

        approving = self.decision == ReviewDecision.Decision.APPROVED
        comment_required = (
            not approving or organisation.require_comment_on_approve
        )
        if comment_required and not comment:
            return Response(
                {"detail": "A comment is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Status change + history row + alerts are saved together.
        # The row is locked so two reviewers cannot decide the same change.
        with transaction.atomic():
            change = get_object_or_404(
                Change.objects.select_for_update().filter(
                    organisation=organisation
                ),
                pk=change_id,
            )
            if change.status != Change.Status.PENDING:
                return Response(
                    {"detail": f"This change is already {change.status}."},
                    status=status.HTTP_409_CONFLICT,
                )

            change.status = self.decision
            change.save(update_fields=["status"])

            ReviewDecision.objects.create(
                change=change,
                reviewer=request.user,
                decision=self.decision,
                comment=comment,
            )

            if approving:
                project_name = change.comparison.project.name
                Alert.objects.bulk_create([
                    Alert(
                        organisation=organisation,
                        change=change,
                        department=department,
                        message=(
                            f"{project_name}: {change.field_name} changed from "
                            f"{change.old_value or '(none)'} to "
                            f"{change.new_value or '(none)'}"
                        )[:500],
                    )
                    for department in change.affected_departments
                    if department in Department.values
                ])

        change = self.get_queryset().get(pk=change.pk)
        return Response(ChangeSerializer(change).data)


class ChangeApproveView(ChangeDecisionView):
    decision = ReviewDecision.Decision.APPROVED


class ChangeRejectView(ChangeDecisionView):
    decision = ReviewDecision.Decision.REJECTED


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

class AlertListView(OrgScopedMixin, APIView):
    def get(self, request):
        alerts = self.org_queryset(Alert).select_related(
            "change__comparison__project"
        )
        # Marketing / Sales users see only their own department's alerts.
        if request.user.role in DEPARTMENT_ROLES:
            alerts = alerts.filter(department=request.user.role)
        return Response(AlertSerializer(alerts, many=True).data)
