"""
CRUD de cuentas bancarias con vistas genéricas basadas en clases (CBV).

Demuestra `ListView` / `CreateView` / `UpdateView` / `DeleteView` de Django,
todo scopeado a la empresa del usuario logueado (`LoginRequiredMixin` +
`get_queryset` filtrado). A diferencia del resto del banco (fetch/JSON), estas
vistas usan el flujo clásico form-POST renderizado en el servidor.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from ..forms import AccountForm
from ..models import BankAccount
from ..services.provisioning import get_or_create_company


def _generate_account_number(company, currency):
    """
    Genera un número de cuenta único para la empresa.

    Formato `<MONEDA>-<empresa>-<secuencia>`; reintenta si por carrera el
    candidato ya existe (el campo `number` es `unique`).
    """
    seq = company.accounts.count() + 1
    while True:
        candidate = f"{currency}-{company.pk:04d}-{seq:03d}"
        if not BankAccount.objects.filter(number=candidate).exists():
            return candidate
        seq += 1


class CompanyScopedMixin(LoginRequiredMixin):
    """
    Base común: resuelve la empresa del usuario y restringe el queryset a sus
    cuentas, para que nadie opere sobre cuentas ajenas (aunque adivine el PK).
    """

    model = BankAccount

    def get_company(self):
        return get_or_create_company(self.request.user)

    def get_queryset(self):
        return self.get_company().accounts.all()


class AccountListView(CompanyScopedMixin, ListView):
    """Lista las cuentas de la empresa, con el saldo anotado (sin N+1)."""

    context_object_name = "accounts"
    paginate_by = 20
    template_name = "bank/bankaccount_list.html"

    def get_queryset(self):
        # `with_balance()` anota el saldo en la misma query (evita un aggregate
        # por fila) y `prefetch_related("transactions")` trae los movimientos de
        # todas las cuentas en una sola query extra, así mostrar la cantidad de
        # movimientos por cuenta no dispara un query por fila (N+1).
        return (
            self.get_company()
            .accounts.with_balance()
            .prefetch_related("transactions")
            .order_by("alias")
        )


class AccountCreateView(CompanyScopedMixin, CreateView):
    """Alta de una cuenta nueva para la empresa del usuario."""

    form_class = AccountForm
    template_name = "bank/bankaccount_form.html"
    success_url = reverse_lazy("bank:account_list")

    def form_valid(self, form):
        company = self.get_company()
        currency = form.cleaned_data["currency"]

        # Solo puede haber una cuenta de monedas (COIN) por empresa: lo refuerza
        # la UniqueConstraint, pero lo avisamos con un error de formulario claro.
        if (
            currency == BankAccount.Currency.COIN
            and company.accounts.filter(
                currency=BankAccount.Currency.COIN
            ).exists()
        ):
            form.add_error(
                "currency", "Ya tenés una cuenta de monedas para esta empresa."
            )
            return self.form_invalid(form)

        form.instance.company = company
        form.instance.number = _generate_account_number(company, currency)
        messages.success(self.request, "Cuenta creada.")
        return super().form_valid(form)


class AccountUpdateView(CompanyScopedMixin, UpdateView):
    """Edición de alias / moneda / estado de una cuenta propia."""

    form_class = AccountForm
    template_name = "bank/bankaccount_form.html"
    success_url = reverse_lazy("bank:account_list")

    def form_valid(self, form):
        messages.success(self.request, "Cuenta actualizada.")
        return super().form_valid(form)


class AccountDeleteView(CompanyScopedMixin, DeleteView):
    """Baja de una cuenta propia, con guardas para no romper el ledger."""

    template_name = "bank/bankaccount_confirm_delete.html"
    success_url = reverse_lazy("bank:account_list")

    def form_valid(self, form):
        account = self.get_object()

        # La cuenta de monedas alimenta el clicker: no se puede borrar.
        if account.currency == BankAccount.Currency.COIN:
            messages.error(
                self.request, "No podés borrar la cuenta de monedas principal."
            )
            return self.render_to_response(self.get_context_data())

        # Borrar una cuenta con saldo eliminaría en cascada su historia de
        # movimientos (el ledger es la fuente de verdad): no se permite.
        if account.balance != 0:
            messages.error(
                self.request,
                "No podés borrar una cuenta con saldo. Movelo o vaciala primero.",
            )
            return self.render_to_response(self.get_context_data())

        messages.success(self.request, "Cuenta eliminada.")
        return super().form_valid(form)
