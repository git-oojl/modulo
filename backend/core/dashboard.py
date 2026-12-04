from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Exists, F, OuterRef, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from appointments.models import Appointment
from closings.models import Closing
from contacts.models import ContactActivity, FollowUp
from properties.models import Property, PropertyMedia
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
        organization = Organization.objects.first()
        try:
            local_zone = ZoneInfo(organization.timezone) if organization else timezone.get_current_timezone()
        except (ZoneInfoNotFoundError, ValueError):
            local_zone = timezone.get_current_timezone()
        today = timezone.localdate(now, local_zone)
        activity_since = now - timedelta(days=30)
        interest_filter = Q(interested_contacts__created_at__gte=activity_since, interested_contacts__created_at__lte=now)
        appointment_filter = Q(appointments__created_at__gte=activity_since, appointments__created_at__lte=now, appointments__status__in=(Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED))
        if not is_manager:
            interest_filter &= Q(interested_contacts__contact__advisor=request.user)
            appointment_filter &= Q(appointments__advisor=request.user)
        elif advisor := request.query_params.get("advisor"):
            interest_filter &= Q(interested_contacts__contact__advisor__public_id=advisor)
            appointment_filter &= Q(appointments__advisor__public_id=advisor)
        hot_properties = properties.filter(status=Property.Status.ACTIVE).annotate(
            recent_interests=Count("interested_contacts", filter=interest_filter, distinct=True),
            recent_appointments=Count("appointments", filter=appointment_filter, distinct=True),
        ).filter(Q(recent_interests__gt=0) | Q(recent_appointments__gt=0)).annotate(activity_total=F("recent_interests") + F("recent_appointments"), has_photo=Exists(PropertyMedia.objects.filter(property=OuterRef("pk")).exclude(file__iendswith=".pdf"))).order_by("-has_photo", "-activity_total", "-updated_at").prefetch_related("media")[:4]
        period = request.query_params.get("period", "all")
        durations = {"week": 7, "month": 30, "quarter": 90, "year": 365}
        if period not in {"all", "custom", *durations}:
            raise ValidationError({"period": "Selecciona un periodo válido."})
        try:
            start = date.fromisoformat(request.query_params["from"]) if request.query_params.get("from") else None
            end = date.fromisoformat(request.query_params["to"]) if request.query_params.get("to") else None
        except ValueError:
            raise ValidationError({"period": "Las fechas deben tener el formato AAAA-MM-DD."})
        if period in durations:
            start, end = today - timedelta(days=durations[period] - 1), today
        elif period == "custom" and (not start or not end):
            raise ValidationError({"period": "Selecciona ambas fechas."})
        if start and end and start > end:
            raise ValidationError({"period": "La fecha inicial debe ser anterior o igual a la final."})
        if end and end > today:
            raise ValidationError({"period": "La fecha final no puede ser posterior a hoy."})
        if start and end and (end - start).days > 36525:
            raise ValidationError({"period": "El rango no puede superar 100 años."})
        if start:
            closings = closings.filter(closed_on__gte=start)
        if end:
            closings = closings.filter(closed_on__lte=end)
        first_day = today - timedelta(days=13)
        daily_counts = {
            item["day"]: item["count"]
            for item in appointments.filter(starts_at__date__gte=first_day, starts_at__date__lte=today)
            .annotate(day=TruncDate("starts_at"))
            .values("day").annotate(count=Count("id"))
        }
        months = [(today.year + (today.month - 1 - offset) // 12, (today.month - 1 - offset) % 12 + 1) for offset in range(5, -1, -1)]
        monthly_totals = {
            (item["month"].year, item["month"].month): item["amount"]
            for item in closings.filter(status=Closing.Status.CURRENT, operation="venta", currency="MXN", closed_on__gte=date(months[0][0], months[0][1], 1), closed_on__lte=today)
            .annotate(month=TruncMonth("closed_on")).values("month").annotate(amount=Sum("amount"))
        }
        monthly_sales = [
            {"month": f"{year:04d}-{month:02d}", "amount": str(monthly_totals.get((year, month), Decimal("0")))}
            for year, month in months
        ]
        current_closings = closings.filter(status=Closing.Status.CURRENT, closed_on__lte=today)
        chart_end = end or today
        chart_start = start or current_closings.order_by("closed_on").values_list("closed_on", flat=True).first() or (chart_end - timedelta(days=179))
        chart_start = min(chart_start, chart_end)
        span = (chart_end - chart_start).days + 1
        granularity = "day" if span <= 14 else "week" if span <= 93 else "month" if span <= 1096 else "year"
        buckets = []
        cursor = chart_start
        while cursor <= chart_end:
            if granularity == "day":
                next_cursor = cursor + timedelta(days=1)
            elif granularity == "week":
                next_cursor = cursor + timedelta(days=7)
            elif granularity == "month":
                next_cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
            else:
                next_cursor = date(cursor.year + 1, 1, 1)
            buckets.append({"start": cursor.isoformat(), "end": min(next_cursor - timedelta(days=1), chart_end).isoformat(), "values": {}})
            cursor = next_cursor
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
            day = closing.closed_on.isoformat()
            bucket = next((item for item in buckets if item["start"] <= day <= item["end"]), None)
            if bucket is not None:
                amounts = bucket["values"].setdefault(closing.currency, {"sales": Decimal("0"), "rentals": Decimal("0"), "commission": Decimal("0")})
                amounts["sales" if closing.operation == "venta" else "rentals"] += closing.amount
                if commission and commission.amount is not None:
                    amounts["commission"] += commission.amount
        return Response({
            "upcoming_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__gte=now, status__in=(Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED)).order_by("starts_at")[:10]],
            "overdue_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__lt=now, status__in=(Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED)).order_by("-starts_at")[:10]],
            "recent_appointments": [{"id": str(item.id), "starts_at": item.starts_at, "contact": item.contact.name, "property": item.property.title if item.property else None, "status": item.status} for item in appointments.filter(starts_at__lt=now).order_by("-starts_at")[:10]],
            "pending_follow_up_count": follow_ups.filter(status=FollowUp.Status.PENDING).count(),
            "pending_follow_ups": [{"id": str(item.id), "contact_id": str(item.contact_id), "due_at": item.due_at, "contact": item.contact.name, "assigned_to": item.assigned_to.display_name, "note": item.note} for item in follow_ups.filter(status=FollowUp.Status.PENDING).order_by("due_at")[:10]],
            "properties_by_status": list(properties.values("status").annotate(count=Count("id")).order_by("status")),
            "hot_properties": [{"id": str(item.id), "title": item.title, "city": item.city, "price": str(item.price), "currency": item.currency, "interests": item.recent_interests, "appointments": item.recent_appointments, "image": request.build_absolute_uri(cover.file.url) if (cover := next((media for media in item.media.all() if media.is_cover), None) or next((media for media in item.media.all() if not media.file.name.lower().endswith('.pdf')), None)) else None} for item in hot_properties],
            "appointment_trends": [{"date": (today - timedelta(days=offset)).isoformat(), "count": daily_counts.get(today - timedelta(days=offset), 0), "previous_count": daily_counts.get(today - timedelta(days=offset + 7), 0)} for offset in range(6, -1, -1)],
            "monthly_sales": monthly_sales,
            "finance_period": {"from": chart_start.isoformat(), "to": chart_end.isoformat(), "granularity": granularity},
            "finance_series": buckets,
            "sales_count": closings.filter(status=Closing.Status.CURRENT, operation="venta").count(),
            "sales_goal": {"target": organization.monthly_sales_target if organization else None, "count": goal_closings.filter(status=Closing.Status.CURRENT, operation="venta", closed_on__year=today.year, closed_on__month=today.month, closed_on__lte=today).count(), "scope": "equipo" if is_manager and not request.query_params.get("advisor") else "personal"},
            "recent_activity": [{"id": str(item.id), "contact_id": str(item.contact_id), "contact": item.contact.name, "type": item.type, "content": item.content, "occurred_at": item.occurred_at} for item in contacts.order_by("-occurred_at")[:10]],
            "money_by_currency": money_by_currency,
            "closings": {"count": current_closings.count(), "amount": (current_closings.aggregate(value=Sum("amount"))["value"] or Decimal("0.00")) if len(money_by_currency) <= 1 else None, "currency": money_by_currency[0]["currency"] if len(money_by_currency) == 1 else None},
        })
