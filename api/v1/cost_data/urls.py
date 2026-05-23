from django.urls import path

from .views import AnomalyListView, CostSummaryView

urlpatterns = [
    path("orgs/<slug:slug>/costs/summary/", CostSummaryView.as_view()),
    path("orgs/<slug:slug>/costs/anomalies/", AnomalyListView.as_view()),
]
