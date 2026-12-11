"""Back office ViewModels (the Create / Edit forms)."""
from django import forms
from django.urls import reverse_lazy
from django.utils import timezone

from dependency_injector.wiring import Provide, inject

from accounts.services import AccountService
from billing.models import BillingCycle, Feature, Plan
from billing.services import BillingService
from config.container import Container
from credits.models import CreditPack
from monitoring.models import Monitor


class BootstrapFormMixin:
    """Adds the Bootstrap classes to widgets, so no field has to declare them."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxSelectMultiple):
                continue  # checkboxes are rendered one by one in the template
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")


class PlanForm(BootstrapFormMixin, forms.ModelForm):
    """ViewModel for a plan: the plan data + the included features (PlanFeature table)."""

    features = forms.ModelMultipleChoiceField(
        queryset=Feature.objects.order_by("code"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Feature-uri incluse",
    )

    class Meta:
        model = Plan
        fields = [
            "code", "name", "description", "price_monthly", "price_yearly", "currency", "monthly_credits",
            "max_monitors", "min_check_interval_sec", "max_status_pages", "max_alert_channels",
            "log_retention_days", "sort_order", "is_active", "features",
        ]
        labels = {
            "code": "Cod",
            "name": "Nume",
            "description": "Descriere",
            "price_monthly": "Preț lunar",
            "price_yearly": "Preț anual",
            "currency": "Monedă",
            "monthly_credits": "Credite incluse pe lună",
            "max_monitors": "Monitoare maxime",
            "min_check_interval_sec": "Interval minim de verificare (secunde)",
            "max_status_pages": "Pagini de status maxime",
            "max_alert_channels": "Canale de alertă maxime",
            "log_retention_days": "Retenția istoricului (zile)",
            "sort_order": "Ordine de afișare",
            "is_active": "Activ (apare în ofertă)",
        }
        help_texts = {"code": "Identificator intern, ex. pro. Unic."}
        error_messages = {"code": {"unique": "Există deja un plan cu acest cod."}}
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def _non_negative(self, name):
        value = self.cleaned_data[name]
        if value is not None and value < 0:
            raise forms.ValidationError("Prețul nu poate fi negativ.")
        return value

    def clean_price_monthly(self):
        return self._non_negative("price_monthly")

    def clean_price_yearly(self):
        return self._non_negative("price_yearly")


class CreditPackForm(BootstrapFormMixin, forms.ModelForm):
    """ViewModel for a credit pack (a one-time top-up)."""

    class Meta:
        model = CreditPack
        fields = ["name", "credits", "price", "currency", "sort_order", "is_active"]
        labels = {
            "name": "Nume",
            "credits": "Credite",
            "price": "Preț",
            "currency": "Monedă",
            "sort_order": "Ordine de afișare",
            "is_active": "Activ (apare în ofertă)",
        }

    def clean_credits(self):
        credits = self.cleaned_data["credits"]
        if credits == 0:
            raise forms.ValidationError("Un pachet trebuie să conțină cel puțin un credit.")
        return credits

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price is not None and price < 0:
            raise forms.ValidationError("Prețul nu poate fi negativ.")
        return price


class FeatureForm(BootstrapFormMixin, forms.ModelForm):
    """ViewModel for a feature."""

    class Meta:
        model = Feature
        fields = ["code", "name", "description"]
        labels = {"code": "Cod", "name": "Nume", "description": "Descriere"}
        help_texts = {"code": "Identificator folosit în cod, ex. webhook_alerts. Unic."}
        error_messages = {"code": {"unique": "Există deja un feature cu acest cod."}}
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}


class ClientSearchField(forms.ModelChoiceField):
    """A client picked by email, in a search box with suggestions instead of a select with every client.

    The suggestions come from backoffice:client_search (see the script in backoffice/base.html);
    without JavaScript the exact email still works.
    """

    def __init__(self, active_only=False, **kwargs):
        url = reverse_lazy("backoffice:client_search")
        super().__init__(
            queryset=None,
            to_field_name="email",
            error_messages={"invalid_choice": "Nu există un client cu acest email. Alege unul din sugestii."},
            widget=forms.TextInput(attrs={
                "placeholder": "Caută după email sau nume…",
                "autocomplete": "off",
                "data-client-search": url,
                "data-active-only": "1" if active_only else "",
            }),
            **kwargs,
        )

    def to_python(self, value):
        # emails are stored lowercase
        return super().to_python((value or "").strip().lower())


class PlanChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, plan):
        if plan.is_free:
            return f"{plan.name} – gratuit"
        return f"{plan.name} – {plan.price_monthly} {plan.currency}/lună · {plan.price_yearly} {plan.currency}/an"


class SubscriptionForm(BootstrapFormMixin, forms.Form):
    """ViewModel for a subscription (like CarViewModel): combines data from 3 tables.

    - the client      → accounts_user      (foreign key Subscription.user)
    - the plan        → billing_plan       (foreign key Subscription.plan)
    - cycle and date  → billing_subscription
    """

    user = ClientSearchField(active_only=True, label="Client")
    plan = PlanChoiceField(queryset=None, label="Plan", empty_label="— alege planul —")
    billing_cycle = forms.ChoiceField(choices=BillingCycle.choices, initial=BillingCycle.MONTHLY, label="Ciclu de facturare")
    start_date = forms.DateField(
        label="Începe la",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        help_text="Abonamentul activ existent al clientului va fi anulat.",
    )

    @inject
    def __init__(
        self,
        *args,
        account_service: AccountService = Provide[Container.account_service],
        billing_service: BillingService = Provide[Container.billing_service],
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        # select lists also come through the injected services, not straight from the ORM
        self.fields["user"].queryset = account_service.active_client_list()
        self.fields["plan"].queryset = billing_service.active_plan_list()


MIN_INTERVAL_SEC = 30


class MonitorForm(BootstrapFormMixin, forms.ModelForm):
    """ViewModel for Create / Edit monitor (like a MonitorViewModel in ASP.NET MVC).

    Fields, types and validation come from the Monitor model:
    text boxes (name, url, keyword, interval_sec), select lists (monitor_type, http_method, user)
    and a checkbox (is_active). Model constraints (e.g. keyword required for the keyword type)
    are checked by form.is_valid().
    """

    user = ClientSearchField(label="Proprietar")

    class Meta:
        model = Monitor
        fields = [
            "name", "url", "monitor_type", "keyword", "http_method", "request_headers", "interval_sec", "is_active", "user",
        ]
        labels = {
            "name": "Nume",
            "url": "URL",
            "monitor_type": "Tip monitor",
            "keyword": "Keyword",
            "http_method": "Metodă HTTP",
            "request_headers": "Headere HTTP",
            "interval_sec": "Interval verificare (secunde)",
            "is_active": "Activ",
            "user": "Proprietar",
        }
        help_texts = {
            "keyword": "Obligatoriu doar pentru tipul Keyword.",
            "request_headers": 'Trimise la fiecare verificare, ca JSON: {"Authorization": "Bearer ..."}.',
        }
        widgets = {
            "url": forms.URLInput(attrs={"placeholder": "https://exemplu.ro"}),
            "interval_sec": forms.NumberInput(attrs={"min": MIN_INTERVAL_SEC}),
        }

    @inject
    def __init__(self, *args, account_service: AccountService = Provide[Container.account_service], **kwargs):
        super().__init__(*args, **kwargs)
        # the owner can only be a client (not a staff account); the list comes through the injected service
        self.fields["user"].queryset = account_service.all_client_list()
        if self.instance.pk:
            self.initial["user"] = self.instance.user.email  # the box shows the email, not the id

    def clean_request_headers(self):
        headers = self.cleaned_data["request_headers"] or {}  # an empty box gives None; the column is NOT NULL
        if not isinstance(headers, dict) or not all(isinstance(v, str) for v in headers.values()):
            raise forms.ValidationError('Headerele se scriu ca obiect JSON: {"Nume": "valoare"}.')
        return headers

    def clean_interval_sec(self):
        # timeout_sec is not in the form, so the model's timeout < interval constraint is not checked here
        interval = self.cleaned_data["interval_sec"]
        if interval < MIN_INTERVAL_SEC:
            raise forms.ValidationError(f"Intervalul minim este {MIN_INTERVAL_SEC} de secunde.")
        return interval

    def clean(self):
        cleaned = super().clean()
        # a clear message on the field; otherwise the model constraint's generic message shows
        if cleaned.get("monitor_type") == Monitor.Type.KEYWORD and not cleaned.get("keyword"):
            self.add_error("keyword", "Completează keyword-ul pentru un monitor de tip Keyword.")
        return cleaned
