from django.urls import path

from .views import CloudAccountListView, PollTriggerView

urlpatterns = [
    path("orgs/<slug:slug>/accounts/", CloudAccountListView.as_view()),
    path("orgs/<slug:slug>/costs/poll/", PollTriggerView.as_view()),
]
