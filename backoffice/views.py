"""Back office controllers (the admin pages, staff only).

Data is read only through the services of the domain apps (accounts, billing, monitoring, ...),
which the DI container injects into each view (see config/container.py).
"""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from dependency_injector.wiring import Provide, inject

from accounts.services import AccountService
from audit.services import AuditService
from billing.services import BillingService
from billing.models import Invoice, Subscription
from monitoring.services import MonitorService
from monitoring.models import Incident, Monitor
from statuspages.services import StatusPageService

from config.container import Container
from credits.services import CreditService

from .forms import CreditPackForm, FeatureForm, MonitorForm, PlanForm, SubscriptionForm

PAGE_SIZE = 25


def _post_data(request):
    """Form data on POST only (an empty POST must still be validated, not treated as a GET)."""
    return request.POST if request.method == "POST" else None


def _status_filters(choices, counts):
    """The filter pills above lists: (value, label, count)."""
    return [("", "Toate", sum(counts.values()))] + [(value, label, counts.get(value, 0)) for value, label in choices]


def _page(request, items):
    """One page of a list (PAGE_SIZE rows), from the ?page= parameter."""
    return Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))


def _or_404(obj, message):
    if obj is None:
        raise Http404(message)
    return obj


# ---------------------------------------------------------------- Dashboard

@staff_member_required
@require_GET
@inject
def dashboard(
    request,
    account_service: AccountService = Provide[Container.account_service],
    billing_service: BillingService = Provide[Container.billing_service],
    monitor_service: MonitorService = Provide[Container.monitor_service],
):
    """Home page: a few numbers about the platform."""
    stats = {
        "clients": account_service.client_count(),
        "active_subscriptions": billing_service.active_subscription_count(),
        "mrr": billing_service.monthly_recurring_revenue(),
        "monitors": monitor_service.monitor_count(),
        "monitors_down": monitor_service.monitor_down_count(),
        "ongoing_incidents": monitor_service.ongoing_incident_count(),
    }
    return render(request, "backoffice/dashboard.html", {"stats": stats})


# ---------------------------------------------------------------- Plans

@staff_member_required
@require_GET
@inject
def plan_list(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Index: all plans."""
    return render(request, "backoffice/plan_list.html", {"plans": billing_service.plan_list()})


@staff_member_required
@require_GET
@inject
def plan_detail(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    """Details: a plan's limits and features."""
    plan = _or_404(billing_service.plan_get(pk), "Planul nu există.")
    return render(request, "backoffice/plan_detail.html", {"plan": plan})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def plan_create(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Create: GET shows the empty form, POST validates and saves."""
    form = PlanForm(_post_data(request))
    if request.method == "POST" and form.is_valid():
        plan = billing_service.plan_create(form.cleaned_data)
        messages.success(request, f"Planul „{plan.name}” a fost adăugat.")
        return redirect("backoffice:plan_detail", pk=plan.pk)
    return render(request, "backoffice/plan_form.html", {"form": form})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def plan_update(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    """Edit: GET shows the prefilled form, POST validates and saves."""
    plan = _or_404(billing_service.plan_get(pk), "Planul nu există.")
    title = plan.name
    was_active = plan.is_active  # form.is_valid() changes the instance before the service rule runs
    form = PlanForm(_post_data(request), instance=plan)
    if request.method == "POST" and form.is_valid():
        plan.is_active = was_active
        try:
            billing_service.plan_update(plan, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f"Planul „{plan.name}” a fost actualizat.")
            return redirect("backoffice:plan_detail", pk=plan.pk)
    return render(request, "backoffice/plan_form.html", {"form": form, "plan": plan, "title": title})


# ---------------------------------------------------------------- Features

@staff_member_required
@require_GET
@inject
def feature_list(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Index: all features, with the plans that include them."""
    return render(request, "backoffice/feature_list.html", {"features": billing_service.feature_list()})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def feature_create(request, billing_service: BillingService = Provide[Container.billing_service]):
    form = FeatureForm(_post_data(request))
    if request.method == "POST" and form.is_valid():
        feature = billing_service.feature_create(form.cleaned_data)
        messages.success(request, f"Feature-ul „{feature.name}” a fost adăugat.")
        return redirect("backoffice:feature_list")
    return render(request, "backoffice/feature_form.html", {"form": form})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def feature_update(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    feature = _or_404(billing_service.feature_get(pk), "Feature-ul nu există.")
    title = feature.name
    form = FeatureForm(_post_data(request), instance=feature)
    if request.method == "POST" and form.is_valid():
        billing_service.feature_update(feature, form.cleaned_data)
        messages.success(request, f"Feature-ul „{feature.name}” a fost actualizat.")
        return redirect("backoffice:feature_list")
    return render(request, "backoffice/feature_form.html", {"form": form, "feature": feature, "title": title})


# ---------------------------------------------------------------- Credit packs

@staff_member_required
@require_GET
@inject
def credit_pack_list(request, credit_service: CreditService = Provide[Container.credit_service]):
    """Index: all credit packs, active or withdrawn."""
    return render(request, "backoffice/credit_pack_list.html", {"packs": _page(request, credit_service.pack_list())})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def credit_pack_create(request, credit_service: CreditService = Provide[Container.credit_service]):
    form = CreditPackForm(_post_data(request))
    if request.method == "POST" and form.is_valid():
        pack = credit_service.pack_create(form.cleaned_data)
        messages.success(request, f"Pachetul „{pack.name}” a fost adăugat.")
        return redirect("backoffice:credit_pack_list")
    return render(request, "backoffice/credit_pack_form.html", {"form": form})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def credit_pack_update(request, pk, credit_service: CreditService = Provide[Container.credit_service]):
    pack = _or_404(credit_service.pack_get(pk), "Pachetul nu există.")
    title = pack.name
    form = CreditPackForm(_post_data(request), instance=pack)
    if request.method == "POST" and form.is_valid():
        credit_service.pack_update(pack, form.cleaned_data)
        messages.success(request, f"Pachetul „{pack.name}” a fost actualizat.")
        return redirect("backoffice:credit_pack_list")
    return render(request, "backoffice/credit_pack_form.html", {"form": form, "pack": pack, "title": title})


@staff_member_required
@require_POST
@inject
def credit_pack_toggle_active(request, pk, credit_service: CreditService = Provide[Container.credit_service]):
    """Delete (logical): withdraws the pack from the offer, or puts it back (POST only)."""
    pack = _or_404(credit_service.pack_get(pk), "Pachetul nu există.")
    try:
        credit_service.pack_set_active(pack, not pack.is_active)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        state = "reactivat" if pack.is_active else "retras din ofertă"
        messages.success(request, f"Pachetul „{pack.name}” a fost {state}.")
    return redirect("backoffice:credit_pack_list")


# ---------------------------------------------------------------- Subscriptions

@staff_member_required
@require_GET
@inject
def subscription_list(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Index: subscriptions, with data from 3 tables (client, plan, subscription) and a status filter."""
    status = request.GET.get("status") or ""
    if status not in Subscription.Status.values:
        status = ""
    context = {
        "subscriptions": _page(request, billing_service.subscription_list(status or None)),
        "filters": _status_filters(Subscription.Status.choices, billing_service.subscription_status_counts()),
        "current_status": status,
    }
    return render(request, "backoffice/subscription_list.html", context)


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def subscription_create(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Create: GET shows the empty form, POST assigns the plan to the client."""
    form = SubscriptionForm(_post_data(request))
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            subscription = billing_service.subscription_create(
                data["user"], data["plan"], data["billing_cycle"], data["start_date"]
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request, f"Clientul {subscription.user.email} a fost abonat la planul {subscription.plan.name}."
            )
            return redirect("backoffice:subscription_list")
    return render(request, "backoffice/subscription_form.html", {"form": form})


@staff_member_required
@require_POST
@inject
def subscription_cancel(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    """Cancels an active subscription (POST only, from the list button)."""
    subscription = _or_404(billing_service.subscription_get(pk), "Abonamentul nu există.")
    try:
        billing_service.subscription_cancel(subscription)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f"Abonamentul lui {subscription.user.email} la {subscription.plan.name} a fost anulat.")
    return redirect("backoffice:subscription_list")


# ---------------------------------------------------------------- Clients

CLIENT_SEARCH_LIMIT = 10


@staff_member_required
@require_GET
@inject
def client_search(request, account_service: AccountService = Provide[Container.account_service]):
    """JSON for the client search boxes in forms: the best matches by email / name, at most 10."""
    query = request.GET.get("q", "").strip()
    if not query:
        return JsonResponse({"results": []})
    status = "active" if request.GET.get("active") else ""
    clients = account_service.client_list(query, status)[:CLIENT_SEARCH_LIMIT]
    return JsonResponse({"results": [
        {"email": c.email, "label": f"{c.email} ({c.get_full_name()})" if c.get_full_name() else c.email}
        for c in clients
    ]})


@staff_member_required
@require_GET
@inject
def client_list(request, account_service: AccountService = Provide[Container.account_service]):
    """Index: clients, with the current plan and monitor count; search and an active / inactive filter."""
    search = request.GET.get("q", "")
    status = request.GET.get("status", "")
    page = _page(request, account_service.client_list(search, status))
    context = {
        "clients": page,
        "page": page,
        "search": search,
        "current_status": status if status in account_service.STATUS_FILTERS else "",
    }
    return render(request, "backoffice/client_list.html", context)


@staff_member_required
@require_GET
@inject
def client_detail(
    request,
    pk,
    account_service: AccountService = Provide[Container.account_service],
    billing_service: BillingService = Provide[Container.billing_service],
    monitor_service: MonitorService = Provide[Container.monitor_service],
    credit_service: CreditService = Provide[Container.credit_service],
):
    """Details: the client's data, with their subscriptions, monitors, invoices and credits."""
    client = _or_404(account_service.client_get(pk), "Clientul nu există.")
    context = {
        "client": client,
        "subscriptions": billing_service.subscription_list_for_user(client),
        "monitors": monitor_service.monitor_list_for_user(client),
        "invoices": billing_service.invoice_list_for_user(client),
        "credit_balance": credit_service.balance(client),
        "credit_transactions": credit_service.transaction_list(client)[:20],
    }
    return render(request, "backoffice/client_detail.html", context)


@staff_member_required
@require_POST
@inject
def client_toggle_active(request, pk, account_service: AccountService = Provide[Container.account_service]):
    """Activates / deactivates the client account (POST only, from the client page)."""
    client = _or_404(account_service.client_get(pk), "Clientul nu există.")
    try:
        account_service.client_set_active(client, not client.is_active)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        state = "activat" if client.is_active else "dezactivat"
        messages.success(request, f"Contul {client.email} a fost {state}.")
    return redirect("backoffice:client_detail", pk=client.pk)


# ---------------------------------------------------------------- Invoices

@staff_member_required
@require_GET
@inject
def invoice_list(request, billing_service: BillingService = Provide[Container.billing_service]):
    """Index: invoices, with a status filter and search by number / email."""
    status = request.GET.get("status") or ""
    if status not in Invoice.Status.values:
        status = ""
    search = request.GET.get("q", "")
    page = _page(request, billing_service.invoice_list(status or None, search))
    context = {
        "invoices": page,
        "page": page,
        "filters": _status_filters(Invoice.Status.choices, billing_service.invoice_status_counts()),
        "current_status": status,
        "search": search,
    }
    return render(request, "backoffice/invoice_list.html", context)


@staff_member_required
@require_GET
@inject
def invoice_detail(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    invoice = _or_404(billing_service.invoice_get(pk), "Factura nu există.")
    return render(request, "backoffice/invoice_detail.html", {"invoice": invoice})


def _change_invoice_status(request, pk, billing_service, action, success):
    invoice = _or_404(billing_service.invoice_get(pk), "Factura nu există.")
    try:
        action(invoice)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f"Factura {invoice.number} a fost marcată ca {success}.")
    return redirect("backoffice:invoice_detail", pk=invoice.pk)


@staff_member_required
@require_POST
@inject
def invoice_mark_paid(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    return _change_invoice_status(request, pk, billing_service, billing_service.invoice_mark_paid, "plătită")


@staff_member_required
@require_POST
@inject
def invoice_mark_failed(request, pk, billing_service: BillingService = Provide[Container.billing_service]):
    return _change_invoice_status(request, pk, billing_service, billing_service.invoice_mark_failed, "eșuată")


# ---------------------------------------------------------------- Monitors (moved from Lab 5)

@staff_member_required
@require_GET
@inject
def monitor_list(request, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Index: all monitors, with a status filter and search."""
    status = request.GET.get("status") or ""
    if status not in Monitor.Status.values:
        status = ""
    search = request.GET.get("q", "")
    page = _page(request, monitor_service.monitor_list(status or None, search))
    context = {
        "monitors": page,
        "page": page,
        "filters": _status_filters(Monitor.Status.choices, monitor_service.monitor_status_counts()),
        "current_status": status,
        "search": search,
    }
    return render(request, "backoffice/monitor_list.html", context)


@staff_member_required
@require_GET
@inject
def monitor_detail(request, pk, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Details: the monitor and its incidents."""
    monitor = _or_404(monitor_service.monitor_get(pk), "Monitorul nu există.")
    context = {"monitor": monitor, "incidents": monitor_service.incident_list_for_monitor(monitor)}
    return render(request, "backoffice/monitor_detail.html", context)


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def monitor_create(request, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Create: GET shows the empty form, POST validates and saves."""
    form = MonitorForm(_post_data(request))
    if request.method == "POST" and form.is_valid():
        monitor = monitor_service.monitor_create(form.cleaned_data)
        messages.success(request, f"Monitorul „{monitor.name}” a fost adăugat.")
        return redirect("backoffice:monitor_detail", pk=monitor.pk)
    return render(request, "backoffice/monitor_form.html", {"form": form})


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def monitor_update(request, pk, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Edit: GET shows the prefilled form, POST validates and saves."""
    monitor = _or_404(monitor_service.monitor_get(pk), "Monitorul nu există.")
    title = monitor.name  # form.is_valid() changes the instance, so the original name is kept separately
    form = MonitorForm(_post_data(request), instance=monitor)
    if request.method == "POST" and form.is_valid():
        monitor_service.monitor_update(monitor, form.cleaned_data)
        messages.success(request, f"Monitorul „{monitor.name}” a fost actualizat.")
        return redirect("backoffice:monitor_detail", pk=monitor.pk)
    return render(request, "backoffice/monitor_form.html", {"form": form, "monitor": monitor, "title": title})


@staff_member_required
@require_POST
@inject
def monitor_toggle_active(request, pk, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Pauses / resumes the monitor (POST only)."""
    monitor = _or_404(monitor_service.monitor_get(pk), "Monitorul nu există.")
    try:
        monitor_service.monitor_set_active(monitor, not monitor.is_active)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        state = "reactivat" if monitor.is_active else "pus pe pauză"
        messages.success(request, f"Monitorul „{monitor.name}” a fost {state}.")
    return redirect("backoffice:monitor_detail", pk=monitor.pk)


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def monitor_delete(request, pk, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Delete (soft): GET shows the confirmation page, POST marks the monitor as deleted."""
    monitor = _or_404(monitor_service.monitor_get(pk), "Monitorul nu există.")
    if request.method == "POST":
        try:
            monitor_service.monitor_delete(monitor)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect("backoffice:monitor_list")
        messages.success(request, f"Monitorul „{monitor.name}” a fost șters. Istoricul lui de incidente a fost păstrat.")
        return redirect("backoffice:monitor_list")
    return render(request, "backoffice/monitor_confirm_delete.html", {"monitor": monitor})


# ---------------------------------------------------------------- Incidents (read-only)

@staff_member_required
@require_GET
@inject
def incident_list(request, monitor_service: MonitorService = Provide[Container.monitor_service]):
    """Index: incidents, ongoing ones first."""
    status = request.GET.get("status") or ""
    if status not in Incident.Status.values:
        status = ""
    context = {
        "incidents": _page(request, monitor_service.incident_list(status or None)),
        "filters": _status_filters(Incident.Status.choices, monitor_service.incident_status_counts()),
        "current_status": status,
    }
    return render(request, "backoffice/incident_list.html", context)


# ---------------------------------------------------------------- Status pages

@staff_member_required
@require_GET
@inject
def status_page_list(
    request,
    status_page_service: StatusPageService = Provide[Container.status_page_service],
):
    return render(request, "backoffice/status_page_list.html", {"pages": _page(request, status_page_service.status_page_list())})


@staff_member_required
@require_GET
@inject
def status_page_detail(
    request,
    pk,
    status_page_service: StatusPageService = Provide[Container.status_page_service],
):
    page = _or_404(status_page_service.status_page_get(pk), "Pagina de status nu există.")
    return render(request, "backoffice/status_page_detail.html", {"page": page})


@staff_member_required
@require_POST
@inject
def status_page_toggle_public(
    request,
    pk,
    status_page_service: StatusPageService = Provide[Container.status_page_service],
):
    """Publishes / unpublishes the status page (POST only)."""
    page = _or_404(status_page_service.status_page_get(pk), "Pagina de status nu există.")
    try:
        status_page_service.status_page_set_public(page, not page.is_public)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        state = "publicată" if page.is_public else "retrasă"
        messages.success(request, f"Pagina „{page.title}” a fost {state}.")
    return redirect("backoffice:status_page_detail", pk=page.pk)


@staff_member_required
@require_http_methods(["GET", "POST"])
@inject
def status_page_delete(
    request,
    pk,
    status_page_service: StatusPageService = Provide[Container.status_page_service],
):
    """Delete (hard): GET shows the confirmation page, POST removes the row from the database."""
    page = _or_404(status_page_service.status_page_get(pk), "Pagina de status nu există.")
    if request.method == "POST":
        title = page.title  # read before delete; the instance loses its pk afterwards
        try:
            status_page_service.status_page_delete(page)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect("backoffice:status_page_detail", pk=pk)
        messages.success(request, f"Pagina „{title}” a fost ștearsă definitiv.")
        return redirect("backoffice:status_page_list")
    return render(request, "backoffice/status_page_confirm_delete.html", {"page": page})


# ---------------------------------------------------------------- Audit (read-only)

@staff_member_required
@require_GET
@inject
def audit_list(request, audit_service: AuditService = Provide[Container.audit_service]):
    """Index: the audit log, with an action filter and search by email, paginated."""
    action = request.GET.get("action", "")
    search = request.GET.get("q", "")
    actions = audit_service.action_list()
    if action not in actions:
        action = ""
    page = _page(request, audit_service.entry_list(action, search))
    context = {"page": page, "actions": actions, "current_action": action, "search": search}
    return render(request, "backoffice/audit_list.html", context)

