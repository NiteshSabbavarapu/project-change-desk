"""
Automated tests.  Run with:  python manage.py test

The real OpenAI API is never called here: ask_openai is replaced
with a fake, so tests are free, fast and always give the same result.
"""
import json
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from .models import (
    Alert, Change, Comparison, DocumentVersion, Organisation, Project, User,
)
from .services import AIError, parse_ai_changes

V1 = ("Project: Cedar Heights (fictional). Entrance facade: limestone. "
      "Clubhouse area: 1,200 sqm. Sales gallery opening: 15 March 2027.")
V2 = ("Project: Cedar Heights (fictional). Entrance facade: terracotta. "
      "Clubhouse area: 1,350 sqm. Sales gallery opening: 22 March 2027.")

FAKE_AI_ANSWER = json.dumps({"changes": [
    {
        "field_name": "Entrance facade",
        "old_value": "limestone", "new_value": "terracotta",
        "evidence_old": "Entrance facade: limestone.",
        "evidence_new": "Entrance facade: terracotta.",
        "affected_departments": ["marketing"],
        "suggested_action": "Update brochure visuals.",
        "confidence": "confirmed",
    },
    {
        "field_name": "Clubhouse area",
        "old_value": "1,200 sqm", "new_value": "1,350 sqm",
        "evidence_old": "Clubhouse area: 1,200 sqm.",
        "evidence_new": "Clubhouse area: 1,350 sqm.",
        "affected_departments": ["marketing", "sales"],
        "suggested_action": "Update area in sales material.",
        "confidence": "confirmed",
    },
]})


def txt(name, content):
    return SimpleUploadedFile(name, content.encode(), content_type="text/plain")


class BaseTestCase(APITestCase):
    """Creates Alpha + Beta with users, like the seed command does."""

    def setUp(self):
        self.alpha = Organisation.objects.create(name="Alpha", slug="alpha")
        self.beta = Organisation.objects.create(name="Beta", slug="beta")
        self.alpha_project = Project.objects.create(
            organisation=self.alpha, name="Cedar Heights")
        self.beta_project = Project.objects.create(
            organisation=self.beta, name="Maple Court")

        self.designer = self.make_user("alpha_designer", self.alpha, "designer")
        self.reviewer = self.make_user("alpha_reviewer", self.alpha, "reviewer")
        self.marketing = self.make_user("alpha_marketing", self.alpha, "marketing")
        self.beta_reviewer = self.make_user("beta_reviewer", self.beta, "reviewer")

    def make_user(self, username, organisation, role):
        return User.objects.create_user(
            username=username, password="test-pass-123",
            organisation=organisation, role=role)

    def login(self, user):
        self.client.force_authenticate(user=user)

    def upload(self, name, content, project=None):
        project = project or self.alpha_project
        return self.client.post(
            f"/api/projects/{project.id}/versions/",
            {"file": txt(name, content)}, format="multipart")

    def upload_both_versions(self):
        """Designer uploads v1 and v2 with a fake AI. Returns the 2 changes."""
        self.login(self.designer)
        self.upload("v1.txt", V1)
        with patch("core.services.ask_openai", return_value=(FAKE_AI_ANSWER, 300)):
            self.upload("v2.txt", V2)
        return list(Change.objects.order_by("id"))


# ---------------------------------------------------------------------------
# 1. ACCESS CONTROL
# ---------------------------------------------------------------------------

class AccessControlTests(BaseTestCase):

    def test_health_check_is_public_and_shows_no_data(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        # Works even when called with a host name Django does not know
        odd_host = self.client.get("/api/health/", HTTP_HOST="10.0.0.5:10000")
        self.assertEqual(odd_host.status_code, 200)

    def test_not_logged_in_is_rejected(self):
        self.assertEqual(self.client.get("/api/projects/").status_code, 401)

    def test_user_sees_only_own_organisation_projects(self):
        self.login(self.beta_reviewer)
        names = [p["name"] for p in self.client.get("/api/projects/").data]
        self.assertEqual(names, ["Maple Court"])

    def test_beta_cannot_reach_alpha_data_by_direct_url(self):
        changes = self.upload_both_versions()
        version = DocumentVersion.objects.first()
        comparison = Comparison.objects.first()

        self.login(self.beta_reviewer)
        alpha_urls = [
            f"/api/projects/{self.alpha_project.id}/",
            f"/api/projects/{self.alpha_project.id}/versions/",
            f"/api/projects/{self.alpha_project.id}/comparisons/",
            f"/api/versions/{version.id}/",
            f"/api/changes/{changes[0].id}/",
        ]
        for url in alpha_urls:
            self.assertEqual(self.client.get(url).status_code, 404, url)

        # Lists come back empty, not with Alpha's rows
        self.assertEqual(self.client.get("/api/changes/").data, [])
        self.assertEqual(self.client.get("/api/alerts/").data, [])

        # A Beta REVIEWER still cannot approve an Alpha change
        response = self.client.post(
            f"/api/changes/{changes[0].id}/approve/", {"comment": "ok"})
        self.assertEqual(response.status_code, 404)
        changes[0].refresh_from_db()
        self.assertEqual(changes[0].status, "pending")
        self.assertEqual(comparison.organisation, self.alpha)

    def test_non_reviewer_cannot_approve_or_reject(self):
        changes = self.upload_both_versions()
        for user in (self.designer, self.marketing):
            self.login(user)
            for action in ("approve", "reject"):
                response = self.client.post(
                    f"/api/changes/{changes[0].id}/{action}/", {"comment": "x"})
                self.assertEqual(response.status_code, 403)
        changes[0].refresh_from_db()
        self.assertEqual(changes[0].status, "pending")

    def test_only_designer_can_upload(self):
        for user in (self.reviewer, self.marketing):
            self.login(user)
            self.assertEqual(self.upload("v1.txt", V1).status_code, 403)
        self.assertEqual(DocumentVersion.objects.count(), 0)

    def test_marketing_sees_only_approved_changes(self):
        changes = self.upload_both_versions()
        self.login(self.reviewer)
        self.client.post(f"/api/changes/{changes[0].id}/approve/", {})

        self.login(self.marketing)
        # Even when asking for pending in the URL
        self.assertEqual(self.client.get("/api/changes/?status=pending").data, [])
        visible = self.client.get("/api/changes/").data
        self.assertEqual([c["id"] for c in visible], [changes[0].id])
        self.assertEqual(
            self.client.get(f"/api/changes/{changes[1].id}/").status_code, 404)

    def test_there_is_no_way_to_edit_a_change_directly(self):
        changes = self.upload_both_versions()
        self.login(self.reviewer)
        url = f"/api/changes/{changes[0].id}/"
        for method in (self.client.put, self.client.patch, self.client.delete):
            self.assertEqual(method(url, {"status": "approved"}).status_code, 405)


# ---------------------------------------------------------------------------
# 2. WORKFLOW
# ---------------------------------------------------------------------------

class WorkflowTests(BaseTestCase):

    def test_full_flow_upload_compare_approve_alert(self):
        # Designer uploads v1: saved, no comparison yet
        self.login(self.designer)
        first = self.upload("v1.txt", V1)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["version"]["version_number"], 1)
        self.assertIsNone(first.data["comparison"])

        # Designer uploads v2: AI runs, 2 pending changes
        with patch("core.services.ask_openai", return_value=(FAKE_AI_ANSWER, 300)):
            second = self.upload("v2.txt", V2)
        self.assertEqual(second.data["version"]["version_number"], 2)
        self.assertEqual(second.data["comparison"]["status"], "completed")
        self.assertEqual(Change.objects.filter(status="pending").count(), 2)

        # v1 was not overwritten
        self.assertEqual(DocumentVersion.objects.get(version_number=1).content, V1)

        facade, clubhouse = Change.objects.order_by("id")

        # Reviewer approves one, rejects the other
        self.login(self.reviewer)
        approved = self.client.post(
            f"/api/changes/{clubhouse.id}/approve/", {"comment": "Confirmed"})
        self.assertEqual(approved.data["status"], "approved")
        self.assertEqual(approved.data["decisions"][0]["reviewer"], "alpha_reviewer")

        # Reject needs a comment
        no_comment = self.client.post(f"/api/changes/{facade.id}/reject/", {})
        self.assertEqual(no_comment.status_code, 400)
        rejected = self.client.post(
            f"/api/changes/{facade.id}/reject/", {"comment": "Not signed off"})
        self.assertEqual(rejected.data["status"], "rejected")

        # A decided change cannot be decided again
        again = self.client.post(f"/api/changes/{clubhouse.id}/reject/",
                                 {"comment": "changed my mind"})
        self.assertEqual(again.status_code, 409)

        # Alerts: one per affected department, only for the approved change
        self.assertEqual(
            sorted(Alert.objects.values_list("department", flat=True)),
            ["marketing", "sales"])

        # Marketing sees its own alert and the approved change only
        self.login(self.marketing)
        alerts = self.client.get("/api/alerts/").data
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["department"], "marketing")
        self.assertIn("Clubhouse area", alerts[0]["message"])
        feed = self.client.get("/api/changes/?status=approved").data
        self.assertEqual([c["field_name"] for c in feed], ["Clubhouse area"])

    def test_ai_timeout_keeps_upload_and_allows_retry(self):
        self.login(self.designer)
        self.upload("v1.txt", V1)

        with patch("core.services.ask_openai",
                   side_effect=AIError("The AI service timed out. Please retry.")):
            response = self.upload("v2.txt", V2)

        # No crash: the upload is saved, the comparison is marked failed
        self.assertEqual(response.status_code, 201)
        self.assertEqual(DocumentVersion.objects.count(), 2)
        comparison = Comparison.objects.get()
        self.assertEqual(comparison.status, "failed")
        self.assertIn("timed out", comparison.error_message)
        self.assertEqual(Change.objects.count(), 0)

        # Retry works once the AI is back
        with patch("core.services.ask_openai", return_value=(FAKE_AI_ANSWER, 300)):
            retry = self.client.post(f"/api/comparisons/{comparison.id}/retry/")
        self.assertEqual(retry.data["status"], "completed")
        self.assertEqual(Change.objects.count(), 2)

        # A completed comparison cannot be run again
        again = self.client.post(f"/api/comparisons/{comparison.id}/retry/")
        self.assertEqual(again.status_code, 409)

    def test_ai_returning_rubbish_does_not_crash(self):
        self.login(self.designer)
        self.upload("v1.txt", V1)
        with patch("core.services.ask_openai", return_value=("not json", 10)):
            response = self.upload("v2.txt", V2)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["comparison"]["status"], "failed")

    def test_invalid_files_are_rejected_and_nothing_is_saved(self):
        self.login(self.designer)
        bad_files = [
            SimpleUploadedFile("brief.docx", b"hello"),          # wrong type
            SimpleUploadedFile("empty.txt", b"   "),              # empty
            SimpleUploadedFile("fake.pdf", b"this is not a pdf"),  # broken PDF
            SimpleUploadedFile("binary.txt", b"\xff\xfe\x00\x9c"),  # not text
        ]
        for bad_file in bad_files:
            response = self.client.post(
                f"/api/projects/{self.alpha_project.id}/versions/",
                {"file": bad_file}, format="multipart")
            self.assertEqual(response.status_code, 400, bad_file.name)
            self.assertIn("detail", response.data)

        missing = self.client.post(
            f"/api/projects/{self.alpha_project.id}/versions/", {},
            format="multipart")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(DocumentVersion.objects.count(), 0)

    def test_organisation_setting_can_require_comment_on_approve(self):
        changes = self.upload_both_versions()
        self.alpha.require_comment_on_approve = True
        self.alpha.save()

        self.login(self.reviewer)
        url = f"/api/changes/{changes[0].id}/approve/"
        self.assertEqual(self.client.post(url, {}).status_code, 400)
        self.assertEqual(self.client.post(url, {"comment": "ok"}).status_code, 200)

    def test_login_returns_token_and_organisation(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "alpha_designer", "password": "test-pass-123"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["token"])
        self.assertEqual(response.data["user"]["organisation"]["name"], "Alpha")

        wrong = self.client.post(
            "/api/auth/login/",
            {"username": "alpha_designer", "password": "wrong"})
        self.assertEqual(wrong.status_code, 400)


# ---------------------------------------------------------------------------
# 3. AI PARSING  (what if the AI invents something?)
# ---------------------------------------------------------------------------

class AIParsingTests(APITestCase):

    def test_good_answer_is_parsed(self):
        changes = parse_ai_changes(FAKE_AI_ANSWER, V1, V2)
        self.assertEqual(len(changes), 2)
        self.assertEqual(changes[0]["field_name"], "Entrance facade")
        self.assertEqual(changes[0]["confidence"], "confirmed")
        self.assertEqual(changes[1]["affected_departments"], ["marketing", "sales"])

    def test_bad_json_or_wrong_shape_raises(self):
        for raw in ("not json", "[]", '{"changes": "none"}', '{"other": []}', None):
            with self.assertRaises(AIError):
                parse_ai_changes(raw, V1, V2)

    def test_invented_change_is_marked_uncertain(self):
        raw = json.dumps({"changes": [{
            "field_name": "Swimming pool",
            "old_value": "25 m", "new_value": "50 m",
            "evidence_old": "Swimming pool: 25 m.",      # not in the document
            "evidence_new": "Swimming pool: 50 m.",
            "affected_departments": ["marketing"],
            "confidence": "confirmed",                   # AI is over-confident
        }]})
        changes = parse_ai_changes(raw, V1, V2)
        self.assertEqual(changes[0]["confidence"], "uncertain")

    def test_rubbish_items_are_cleaned(self):
        raw = json.dumps({"changes": [
            "just a string",                                         # not an object
            {"field_name": "", "old_value": "a", "new_value": "b"},  # no name
            {"field_name": "Same", "old_value": "x", "new_value": "x"},  # no change
            {
                "field_name": "Entrance facade",
                "old_value": "limestone", "new_value": "terracotta",
                "evidence_old": "Entrance facade: limestone.",
                "evidence_new": "Entrance facade: terracotta.",
                "affected_departments": ["Marketing", "finance", "marketing"],
                "confidence": "very sure",
            },
        ]})
        changes = parse_ai_changes(raw, V1, V2)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["affected_departments"], ["marketing"])
        self.assertEqual(changes[0]["confidence"], "uncertain")
