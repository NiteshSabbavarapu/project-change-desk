from django.urls import path

from . import views

urlpatterns = [
    # Auth
    path("auth/login/", views.LoginView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),

    # Projects
    path("projects/", views.ProjectListView.as_view()),
    path("projects/<int:project_id>/", views.ProjectDetailView.as_view()),

    # Document versions
    path("projects/<int:project_id>/versions/", views.VersionListView.as_view()),
    path("versions/<int:version_id>/", views.VersionDetailView.as_view()),

    # Comparisons (AI runs)
    path("projects/<int:project_id>/comparisons/", views.ComparisonListView.as_view()),
    path("comparisons/<int:comparison_id>/retry/", views.ComparisonRetryView.as_view()),

    # Changes
    path("changes/", views.ChangeListView.as_view()),
    path("changes/<int:change_id>/", views.ChangeDetailView.as_view()),
    path("changes/<int:change_id>/approve/", views.ChangeApproveView.as_view()),
    path("changes/<int:change_id>/reject/", views.ChangeRejectView.as_view()),

    # Alerts
    path("alerts/", views.AlertListView.as_view()),
]
