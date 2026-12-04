from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from appointments.models import Appointment
from closings.models import Closing
from contacts.models import ContactActivity, FollowUp
from properties.models import Property
from organizations.models import Organization
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .permissions import scoped_appointment_queryset, scoped_closing_queryset, scoped_contact_queryset, scoped_property_queryset


class DashboardView(APIView):
    """Role-scoped operational snapshot, intentionally not a BI product."""

    def get(self, request):
        now = timezone.now()
        appointments = scoped_appointment_queryset(Appointment.objects.select_related("contact", "property", "advisor"), request.user)
        contacts = ContactActivity.objects.select_related("contact", "created_by")
        follow_ups = FollowUp.objects.select_related("contact", "assigned_to")
        if not (request.user.is_superuser or request.user.role in {"gerencia", "administrador"}):
            follow_ups = follow_ups.filter(assigned_to=request.user)
        properties = scoped_property_queryset(Property.objects.all(), request.user)
        closings = scoped_closing_queryset(Closing.objects.filter(trashed_at__isnull=True), request.user)
        is_manager = request.user.is_superuser or request.user.role in {"gerencia", "administrador"}
        if is_manager and (advisor := request.query_params.get("advisor")):
            appointments = appointments.filter(advisor__public_id=advisor)
            follow_ups = follow_ups.filter(assigned_to__public_id=advisor)
            properties = properties.filter(advisor__public_id=advisor)
            closings = closings.filter(advisor__public_id=advisor)
            contacts = contacts.filter(contact__advisor__public_id=advisor)
        elif not is_manager:
            contacts = contacts.filter(contact__advisor=request.user)
        goal_closings = closings
        if property_status := request.query_params.get("property_status"):
            properties = properties.filter(status=property_status)
        if date_from := request.query_params.get("from"):
            closings = closings.filter(closed_on__gte=date_from)
        if date_to := request.query_params.get("to"):
            closings = closings.filter(closed_on__lte=date_to)
        organization = Organization.objects.first()
        try:
            local_zone = ZoneInfo(organization.timezone) if organization else timezone.get_current_timezone()
        except (ZoneInfoNotFoundError, ValueError):
            local_zone = timezone.get_current_timezone()
        today = timezone.localdate(now, local_zone)
        first_day = today - timedelta(days=13)
        daily_counts = {
            item["day"]: item["count"]
            for item in appointments.filter(starts_at__date__gte=first_day, starts_at__date__lte=today)
            .annotate(day=TruncDate("starts_at"))
            .values("day").annotate(count=Count("id"))
        }
        months = [(today.year + (today.month - 1 - offset) // 12, (today.month - 1 - offset) % 12 + 1) for offset in range(5, -1, -1)]
        monthly_sales = [
            {"month": f"{year:04d}-{month:02d}", "amount": str(closings.filter(
                status=Closing.Status.CURRENT, operation="venta", currency="MXN",
                closed_on__year=year, closed_on__month=month, closed_on__lte=today,
            ).aggregate(value=Sum("amount"))["value"] or Decimal("0"))}
            for year, month in months
        ]
        current_closings = closings.filter(status=Closing.Status.CURRENT, closed_on__lte=today)
        money_by_currency = list(current_closings.values("currency").annotate(
            count=Count("id"),
            sales=Sum("amount", filter=Q(operation="venta")),
            rentals=Sum("amount", filter=Q(operation="renta")),
            pending_commission=Sum("commission__amount", filter=Q(commission__status="pendiente")),
            reported_commission=Sum("commission__amount", filter=Q(commission__status="reportada_pagada")),
            confirmed_commission=Sum("commission__amount", filter=Q(commission__payment_confirmed_at__isnull=False)),
            uncalculated_commissions=Count("id", filter=Q(commission__amount__isnull=True)),
        ).order_by("currency"))
        currency_totals = {item["currency"]: item for item in money_by_currency}
        for item in money_by_currency:
            item.update(agent_share=Decimal("0"), business_share=Decimal("0"), unsplit_commissions=0)
        for closing in current_closings.select_related("commission"):
            commission = getattr(closing, "commission", None)
            totals = currency_totals[closing.currency]
            if commission is None or commission.agent_amount is None:
                totals["unsplit_commissions"] += 1
            else:
                totals["agent_share"] += commission.agent_amount
                totals["business_share"] += commission.business_amount
        return Response({
            "upcoming_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__gte=now, status__in=(Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED)).order_by("starts_at")[:10]],
            "overdue_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__lt=now, status__in=(Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED)).order_by("-starts_at")[:10]],
            "recent_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__lt=now).order_by("-starts_at")[:10]],
            "pending_follow_up_count": follow_ups.filter(status=FollowUp.Status.PENDING).count(),
            "pending_follow_ups": [{"id": str(item.id), "contact_id": str(item.contact_id), "due_at": item.due_at, "contact": item.contact.name, "assigned_to": item.assigned_to.display_name, "note": item.note} for item in follow_ups.filter(status=FollowUp.Status.PENDING).order_by("due_at")[:10]],
            "properties_by_status": list(properties.values("status").annotate(count=Count("id")).order_by("status")),
            "appointment_trends": [{"date": (today - timedelta(days=offset)).isoformat(), "count": daily_counts.get(today - timedelta(days=offset), 0), "previous_count": daily_counts.get(today - timedelta(days=offset + 7), 0)} for offset in range(6, -1, -1)],
            "monthly_sales": monthly_sales,
            "sales_count": closings.filter(status=Closing.Status.CURRENT, operation="venta").count(),
            "sales_goal": {"target": organization.monthly_sales_target if organization else None, "count": goal_closings.filter(status=Closing.Status.CURRENT, operation="venta", closed_on__year=today.year, closed_on__month=today.month, closed_on__lte=today).count(), "scope": "equipo" if is_manager and not request.query_params.get("advisor") else "personal"},
            "recent_activity": [{"id": str(item.id), "contact_id": str(item.contact_id), "contact": item.contact.name, "type": item.type, "content": item.content, "occurred_at": item.occurred_at} for item in contacts.order_by("-occurred_at")[:10]],
            "money_by_currency": money_by_currency,
            "closings": {"count": current_closings.count(), "amount": (current_closings.aggregate(value=Sum("amount"))["value"] or Decimal("0.00")) if len(money_by_currency) <= 1 else None, "currency": money_by_currency[0]["currency"] if len(money_by_currency) == 1 else None},
        })
