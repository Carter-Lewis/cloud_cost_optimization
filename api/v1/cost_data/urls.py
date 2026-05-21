from django.urls import path

from .views import CostSummaryView

urlpatterns = [
    path("orgs/<slug:slug>/costs/summary/", CostSummaryView.as_view()),
]
