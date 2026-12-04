from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from core.permissions import is_manager, scoped_contact_queryset, scoped_property_queryset
from properties.models import Property

from .models import Contact, ContactActivity, FollowUp, PropertyInterest
from .serializers import ContactActivitySerializer, ContactSerializer, FollowUpSerializer, PropertyInterestSerializer


class ContactViewSet(viewsets.ModelViewSet):
    serializer_class = ContactSerializer
    lookup_field = "id"

    def get_queryset(self):
        queryset = scoped_contact_queryset(Contact.objects.select_related("advisor", "source").prefetch_related("activities__created_by", "interests__property__advisor", "interests__property__media", "follow_ups__assigned_to"), self.request.user)
        for key in ("status", "source"):
            if value := self.request.query_params.get(key):
                queryset = queryset.filter(**{key: value})
        if value := self.request.query_params.get("advisor"):
            queryset = queryset.filter(advisor__public_id=value)
        if value := self.request.query_params.get("q"):
            queryset = queryset.filter(Q(name__icontains=value) | Q(phone__icontains=value) | Q(email__icontains=value))
        return queryset

    def perform_create(self, serializer):
        serializer.save(advisor=serializer.validated_data.get("advisor") if is_manager(self.request.user) else self.request.user)

    def perform_update(self, serializer):
        contact = self.get_object()
        if not is_manager(self.request.user) and contact.advisor_id != self.request.user.id:
            self.permission_denied(self.request)
        if not is_manager(self.request.user) and "advisor" in serializer.validated_data and serializer.validated_data["advisor"] != self.request.user:
            self.permission_denied(self.request, message="Solo gerencia puede reasignar contactos.")
        previous_status = contact.status
        contact = serializer.save()
        if contact.status != previous_status:
            ContactActivity.objects.create(
                contact=contact,
                type=ContactActivity.Type.STATUS_CHANGE,
                content=f"Estado cambiado de {previous_status} a {contact.status}.",
                occurred_at=timezone.now(),
                created_by=self.request.user,
            )

    def destroy(self, request, *args, **kwargs):
        contact = self.get_object()
        if not is_manager(request.user) and contact.advisor_id != request.user.id:
            self.permission_denied(request)
        contact.status = Contact.Status.INACTIVE
        contact.save(update_fields=("status", "updated_at"))
        return Response(status=204)

    @action(detail=True, methods=["get", "post"], url_path="activities")
    def activities(self, request, id=None):
        contact = self.get_object()
        if request.method == "GET":
            return Response(ContactActivitySerializer(contact.activities.select_related("created_by"), many=True).data)
        serializer = ContactActivitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(contact=contact, created_by=request.user)
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["get", "post"], url_path="interests")
    def interests(self, request, id=None):
        contact = self.get_object()
        if request.method == "GET":
            return Response(PropertyInterestSerializer(contact.interests.select_related("property"), many=True, context={"request": request}).data)
        serializer = PropertyInterestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        property = serializer.validated_data["property"]
        if not scoped_property_queryset(Property.objects.all(), request.user).filter(pk=property.pk).exists():
            raise PermissionDenied()
        if PropertyInterest.objects.filter(contact=contact, property=property).exists():
            raise serializers.ValidationError({"property_id": "Esta propiedad ya está vinculada."})
        serializer.save(contact=contact)
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["delete"], url_path="interests/(?P<interest_id>[^/.]+)")
    def remove_interest(self, request, id=None, interest_id=None):
        interest = get_object_or_404(self.get_object().interests, pk=interest_id)
        interest.delete()
        return Response(status=204)

    @action(detail=True, methods=["get", "post"], url_path="follow-ups")
    def follow_ups(self, request, id=None):
        contact = self.get_object()
        if request.method == "GET":
            return Response(FollowUpSerializer(contact.follow_ups.select_related("assigned_to", "completed_by"), many=True, context={"request": request}).data)
        serializer = FollowUpSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not is_manager(request.user) and serializer.validated_data.get("assigned_to", request.user) != request.user:
            self.permission_denied(request, message="Solo gerencia puede asignar seguimientos a otros agentes.")
        serializer.save(contact=contact, assigned_to=serializer.validated_data.get("assigned_to", request.user))
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["post"], url_path="follow-ups/(?P<follow_up_id>[^/.]+)/complete")
    def complete_follow_up(self, request, id=None, follow_up_id=None):
        follow_up = get_object_or_404(self.get_object().follow_ups, id=follow_up_id)
        if not is_manager(request.user) and follow_up.assigned_to_id != request.user.id:
            self.permission_denied(request)
        follow_up.status = FollowUp.Status.COMPLETED
        follow_up.completed_at = timezone.now()
        follow_up.completed_by = request.user
        follow_up.save(update_fields=("status", "completed_at", "completed_by", "updated_at"))
        return Response(FollowUpSerializer(follow_up, context={"request": request}).data)

    @action(detail=True, methods=["patch"], url_path="follow-ups/(?P<follow_up_id>[^/.]+)")
    def update_follow_up(self, request, id=None, follow_up_id=None):
        follow_up = get_object_or_404(self.get_object().follow_ups, id=follow_up_id)
        if not is_manager(request.user) and follow_up.assigned_to_id != request.user.id:
            self.permission_denied(request)
        if follow_up.status != FollowUp.Status.PENDING:
            raise serializers.ValidationError("Solo se pueden editar seguimientos pendientes.")
        serializer = FollowUpSerializer(follow_up, data={key: request.data[key] for key in ("due_at", "note") if key in request.data}, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
