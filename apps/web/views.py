from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.views import View

from apps.accounts.models import Organization
from apps.cloud_accounts.models import CloudAccount
from apps.cost_data.models import DailyCost


def _user_orgs(user):
    return Organization.objects.filter(memberships__user=user)


def _active_org(user, slug=None):
    orgs = _user_orgs(user)
    if slug:
        return orgs.filter(slug=slug).first()
    return orgs.first()


class LoginView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect("web:dashboard")
        return render(request, "web/login.html")

    def post(self, request):
        email = request.POST.get("email", "")
        password = request.POST.get("password", "")
        user = authenticate(request, username=email, password=password)
        if user:
            login(request, user)
            return redirect(request.GET.get("next", "/"))
        return render(request, "web/login.html", {"error": "Invalid email or password."})


def logout_view(request):
    logout(request)
    return redirect("web:login")


class DashboardView(LoginRequiredMixin, View):
    login_url = "/login/"

    def get(self, request):
        orgs = list(_user_orgs(request.user))
        slug = request.GET.get("org")
        org = _active_org(request.user, slug) or (orgs[0] if orgs else None)

        context = {"orgs": orgs, "org": org}

        if org:
            start = date.today() - timedelta(days=30)
            qs = DailyCost.objects.filter(
                cloud_account__organization=org,
                date__gte=start,
            )
            total = qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")

            by_service = list(
                qs.values("service").annotate(total=Sum("amount")).order_by("-total")[:10]
            )
            by_region = list(qs.values("region").annotate(total=Sum("amount")).order_by("-total"))
            daily = list(qs.values("date").annotate(total=Sum("amount")).order_by("date"))

            context.update(
                {
                    "total": total,
                    "by_service": by_service,
                    "by_region": by_region,
                    "daily_labels": [str(r["date"]) for r in daily],
                    "daily_values": [float(r["total"]) for r in daily],
                    "start": start,
                }
            )

        return render(request, "web/dashboard.html", context)


class AccountsView(LoginRequiredMixin, View):
    login_url = "/login/"

    def get(self, request):
        orgs = list(_user_orgs(request.user))
        slug = request.GET.get("org")
        org = _active_org(request.user, slug) or (orgs[0] if orgs else None)

        accounts = CloudAccount.objects.filter(organization=org).order_by("name") if org else []

        return render(
            request,
            "web/accounts.html",
            {
                "orgs": orgs,
                "org": org,
                "accounts": accounts,
            },
        )
