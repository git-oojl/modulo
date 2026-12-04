from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone

from core.permissions import IsManager, is_manager, scoped_closing_queryset

from .models import Closing
from .serializers import ClosingSerializer, CommissionEstimateSerializer
from .services import correct_closing, register_closing, void_closing


class ClosingViewSet(viewsets.ModelViewSet):
    serializer_class = ClosingSerializer
    lookup_field = "id"

    def get_queryset(self):
        queryset = scoped_closing_queryset(
            Closing.objects.select_related("property", "property__advisor", "contact", "contact__advisor", "contact__source", "advisor", "commission")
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
        if self.action in {"update", "partial_update", "destroy", "void", "commission", "restore"}:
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
        if closing.status != Closing.Status.CURRENT:
            return Response({"detail": "No se puede modificar la comisión de un cierre anulado."}, status=status.HTTP_400_BAD_REQUEST)
        commission = closing.commission
        serializer = CommissionEstimateSerializer(commission, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
