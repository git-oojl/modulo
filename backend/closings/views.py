from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone
from django.db import transaction
from django.http import FileResponse, Http404
from pathlib import Path
from rest_framework import serializers

from core.permissions import IsManager, is_manager, scoped_closing_queryset

from .models import Closing
from .serializers import ClosingSerializer, CommissionEstimateSerializer
from .services import correct_closing, register_closing, void_closing


class ClosingViewSet(viewsets.ModelViewSet):
    serializer_class = ClosingSerializer
    lookup_field = "id"

    def get_queryset(self):
        queryset = scoped_closing_queryset(
            Closing.objects.select_related("property", "property__advisor", "contact", "contact__advisor", "contact__source", "advisor", "commission", "commission__payment_confirmed_by")
            .prefetch_related("property__media", "contact__activities__created_by", "contact__interests__property__advisor", "contact__interests__property__media", "contact__follow_ups__assigned_to"),
            self.request.user,
        )
        if self.action == "restore" or (self.action == "list" and self.request.query_params.get("trash") == "1"):
            if not is_manager(self.request.user):
                raise PermissionDenied()
            queryset = queryset.filter(trashed_at__isnull=False)
        else:
            queryset = queryset.filter(trashed_at__isnull=True)
        for key in ("status", "operation"):
            if value := self.request.query_params.get(key):
                queryset = queryset.filter(**{key: value})
        if value := self.request.query_params.get("advisor"):
            queryset = queryset.filter(advisor__public_id=value)
        if value := self.request.query_params.get("commission_status"):
            queryset = queryset.filter(commission__status=value)
        if date_from := self.request.query_params.get("from"):
            queryset = queryset.filter(closed_on__gte=date_from)
        if date_to := self.request.query_params.get("to"):
            queryset = queryset.filter(closed_on__lte=date_to)
        return queryset

    def get_permissions(self):
        if self.action in {"update", "partial_update", "destroy", "void", "commission", "restore", "confirm_payment"} or (self.action == "payment_proof" and self.request.method != "GET"):
            return [IsManager()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if not is_manager(request.user):
            if data["property"].advisor_id != request.user.id or data["contact"].advisor_id != request.user.id:
                raise PermissionDenied("Solo puedes cerrar propiedades y contactos asignados a ti.")
            data["advisor"] = request.user
        try:
            closing = register_closing(data={**data, "advisor": data.get("advisor", request.user)}, actor=request.user)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(closing).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        closing = self.get_object()
        serializer = self.get_serializer(closing, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            corrected = correct_closing(closing=closing, data=dict(serializer.validated_data))
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(corrected).data)

    def destroy(self, request, *args, **kwargs):
        closing = self.get_object()
        if closing.status != Closing.Status.VOID:
            return Response({"detail": "Solo se pueden enviar a la papelera los cierres anulados."}, status=status.HTTP_400_BAD_REQUEST)
        closing.trashed_at = timezone.now()
        closing.save(update_fields=("trashed_at", "updated_at"))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def restore(self, request, id=None):
        closing = self.get_object()
        closing.trashed_at = None
        closing.save(update_fields=("trashed_at", "updated_at"))
        return Response(self.get_serializer(closing).data)

    @action(detail=True, methods=["post"])
    def void(self, request, id=None):
        return Response(self.get_serializer(void_closing(closing=self.get_object(), actor=request.user)).data)

    @action(detail=True, methods=["patch"])
    def commission(self, request, id=None):
        closing = self.get_object()
        with transaction.atomic():
            closing = Closing.objects.select_for_update().get(pk=closing.pk)
            if closing.status != Closing.Status.CURRENT:
                return Response({"detail": "No se puede modificar la comisión de un cierre anulado."}, status=status.HTTP_400_BAD_REQUEST)
            commission = closing.commission
            serializer = CommissionEstimateSerializer(commission, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            if commission.payment_confirmed_at and any(value != getattr(commission, key) for key, value in serializer.validated_data.items()):
                raise serializers.ValidationError("Retira la confirmación del pago antes de cambiar la comisión.")
            serializer.save()
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="confirm-payment")
    def confirm_payment(self, request, id=None):
        value = serializers.BooleanField().run_validation(request.data.get("confirmed", serializers.empty))
        with transaction.atomic():
            closing = Closing.objects.select_for_update().get(pk=self.get_object().pk)
            if closing.status != Closing.Status.CURRENT:
                return Response({"detail": "Solo se pueden confirmar cierres vigentes."}, status=400)
            commission = closing.commission
            if value and commission.amount is None:
                return Response({"detail": "Define primero el porcentaje de comisión."}, status=400)
            if value and not commission.payment_confirmed_at:
                commission.payment_confirmed_at = timezone.now()
                commission.payment_confirmed_by = request.user
                commission.status = commission.Status.REPORTED_PAID
                commission.save()
            elif not value and commission.payment_confirmed_at:
                commission.payment_confirmed_at = None
                commission.payment_confirmed_by = None
                commission.save()
        return Response(CommissionEstimateSerializer(commission).data)

    @action(detail=True, methods=["get", "post", "delete"], url_path="payment-proof")
    def payment_proof(self, request, id=None):
        closing = self.get_object()
        if request.method == "GET":
            if not closing.commission.payment_proof:
                raise Http404
            try:
                file = closing.commission.payment_proof.open("rb")
            except FileNotFoundError:
                raise Http404
            response = FileResponse(file, as_attachment=True, filename="comprobante" + Path(closing.commission.payment_proof.name).suffix)
            response["Cache-Control"] = "private, no-store"
            response["X-Content-Type-Options"] = "nosniff"
            return response
        with transaction.atomic():
            closing = Closing.objects.select_for_update().get(pk=closing.pk)
            commission = closing.commission
            if closing.status != Closing.Status.CURRENT or commission.payment_confirmed_at:
                return Response({"detail": "Retira la confirmación y verifica que el cierre esté vigente antes de cambiar el comprobante."}, status=400)
            old_name = commission.payment_proof.name
            if request.method == "POST":
                uploaded = request.FILES.get("file")
                if not uploaded or uploaded.size > 10 * 1024 * 1024:
                    return Response({"detail": "Selecciona un archivo de hasta 10 MB."}, status=400)
                header = uploaded.read(16)
                uploaded.seek(0)
                ext = Path(uploaded.name).suffix.lower()
                signatures = {".pdf": header.startswith(b"%PDF-"), ".jpg": header.startswith(b"\xff\xd8\xff"), ".jpeg": header.startswith(b"\xff\xd8\xff"), ".png": header.startswith(b"\x89PNG\r\n\x1a\n"), ".webp": header.startswith(b"RIFF") and header[8:12] == b"WEBP"}
                if not signatures.get(ext, False):
                    return Response({"detail": "El comprobante debe ser PDF, JPEG, PNG o WEBP válido."}, status=400)
                commission.payment_proof = uploaded
            else:
                commission.payment_proof = ""
            commission.save()
            if old_name:
                storage = commission._meta.get_field("payment_proof").storage
                transaction.on_commit(lambda: storage.delete(old_name))
        return Response(CommissionEstimateSerializer(commission).data)
