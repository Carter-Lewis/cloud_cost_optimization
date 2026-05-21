from django.urls import path

from .views import AddAWSAccountView, CloudAccountListView, PollTriggerView

urlpatterns = [
    path("orgs/<slug:slug>/accounts/", CloudAccountListView.as_view()),
    path("orgs/<slug:slug>/accounts/add/", AddAWSAccountView.as_view()),
    path("orgs/<slug:slug>/costs/poll/", PollTriggerView.as_view()),
]
