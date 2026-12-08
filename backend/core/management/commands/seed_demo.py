from datetime import datetime, time, timedelta
from decimal import Decimal
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import AccessRequest, AdvisorProfile, User
from appointments.models import Appointment
from appointments.services import complete_appointment
from closings.models import Closing, CommissionEstimate
from closings.services import register_closing, void_closing
from contacts.models import Contact, ContactActivity, FollowUp, PropertyInterest
from organizations.models import LeadSource, Organization
from properties.models import Property, PropertyMedia


class Command(BaseCommand):
    help = "Crea o actualiza un entorno demo completo, sintético e idempotente para Modulo."
    demo_password = "DemoPassword123!"

    def handle(self, *args, **options):
        self.photo_definitions = self.load_photo_definitions()
        organization = Organization.objects.first()
        if organization is None:
            organization = Organization.objects.create(
                name="Modulo Bienes Raíces Baja California",
                legal_name="Modulo Bienes Raíces Baja California, S.A. de C.V.",
                timezone="America/Tijuana",
                default_language="es-MX",
                currency="MXN",
                public_catalogue_enabled=False,
                monthly_sales_target=5,
            )
        if organization.name == "Modulo Bienes Raíces Baja California · DEMO":
            organization.name = "Modulo Bienes Raíces Baja California"
            if organization.legal_name == "Modulo Bienes Raíces Baja California, S.A. de C.V. · DEMO":
                organization.legal_name = "Modulo Bienes Raíces Baja California, S.A. de C.V."
            organization.save(update_fields=("name", "legal_name", "updated_at"))
        try:
            reference_day = timezone.localdate(timezone.now(), ZoneInfo(organization.timezone))
        except (ZoneInfoNotFoundError, ValueError):
            reference_day = timezone.localdate()
        sources = self.seed_sources()
        users = self.seed_users()
        properties = self.seed_properties(users)
        self.seed_photographed_properties(users)
        contacts = self.seed_contacts(users, sources)
        self.seed_access_requests(users)
        self.seed_photographed_interests(contacts)
        self.seed_relationships(contacts, properties, users, reference_day)
        self.seed_appointments(contacts, properties, users, sources, reference_day)
        self.seed_closings(contacts, properties, users, reference_day)
        self.seed_dashboard_examples(contacts, users, sources, reference_day)
        self.seed_extended_portfolio(users, sources, reference_day)
        self.seed_additional_inventory(users)
        self.stdout.write(self.style.SUCCESS(f"Entorno de muestra listo para {organization.name}."))
        self.stdout.write("Contraseña inicial de cuentas nuevas: DemoPassword123! (las existentes conservan su contraseña).")
        self.stdout.write("Accesos: admin.demo, gerencia.demo, camila.ramos, diego.mendoza, sofia.soto y mateo.ruiz.")

    def seed_sources(self):
        names = ("guardia", "contacto_personal", "sitio_web", "recomendacion", "redes_sociales", "portales", "otro")
        return {name: LeadSource.objects.get_or_create(name=name, defaults={"active": True, "sort_order": position})[0] for position, name in enumerate(names)}

    def seed_users(self):
        definitions = (
            ("admin.demo", "Admin", "", "administracion.demo@example.test", User.Role.ADMIN, "+52 664 555 0100", "ADM-0001"),
            ("gerencia.demo", "Mariana", "Cortés", "gerencia.demo@example.test", User.Role.MANAGER, "+52 664 555 0101", "GER-0001"),
            ("camila.ramos", "Camila", "Ramos", "camila.ramos@example.test", User.Role.ADVISOR, "+52 664 555 0102", "BC-ASE-1042"),
            ("diego.mendoza", "Diego", "Mendoza", "diego.mendoza@example.test", User.Role.ADVISOR, "+52 664 555 0103", "BC-ASE-1187"),
            ("sofia.soto", "Sofía", "Soto", "sofia.soto@example.test", User.Role.ADVISOR, "+52 664 555 0104", "BC-ASE-1221"),
            ("mateo.ruiz", "Mateo", "Ruiz", "mateo.ruiz@example.test", User.Role.ADVISOR, "+52 664 555 0105", "BC-ASE-1329"),
        )
        users = {}
        for username, first_name, last_name, email, role, phone, license_number in definitions:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.first_name, user.last_name = first_name, last_name
                user.email, user.role = email, role
                user.is_active = True
                user.is_staff = role in {User.Role.ADMIN, User.Role.MANAGER}
                user.is_superuser = role == User.Role.ADMIN
                user.set_password(self.demo_password)
                user.save()
            AdvisorProfile.objects.get_or_create(user=user, defaults={"phone": phone, "license_number": license_number, "active": True})
            users[username] = user
        return users

    def seed_properties(self, users):
        legacy_titles = {
            "terreno-santa-fe": ("DEMO · Terreno residencial en Santa Fe",),
            "local-otay": ("DEMO · Local comercial en Otay",),
            "depa-hipodromo": ("DEMO · Departamento para remodelar",),
            "casa-cerrada": ("DEMO · Casa cerrada en La Mesa",),
            "depa-cerrado": ("DEMO · Departamento cerrado en Centro",),
        }
        definitions = (
            ("casa-centro", "DEMO · Casa contemporánea en Cacho", "casa", "venta", "activa", "4850000.00", "Tijuana", "Cacho", 3, 2, 2, "186", "220", "camila.ramos", True, "Terraza, cocina integral, estudio y seguridad 24/7."),
            ("depa-rio", "DEMO · Departamento con vista en Zona Río", "departamento", "venta", "activa", "3250000.00", "Tijuana", "Zona Río", 2, 2, 2, "112", None, "diego.mendoza", True, "Amenidades, balcón y dos cajones de estacionamiento."),
            ("loft-playas", "DEMO · Loft amueblado frente al mar", "departamento", "renta", "activa", "24500.00", "Tijuana", "Playas de Tijuana", 1, 1, 1, "68", None, "sofia.soto", True, "Renta mensual; incluye mantenimiento y mobiliario."),
            ("terreno-santa-fe", "DEMO · Terreno residencial en San Marcos", "terreno", "venta", "activa", "1180000.00", "Mexicali", "San Marcos", None, None, None, None, "200", "mateo.ruiz", True, "Lote nivelado en Mexicali, con servicios a pie de lote."),
            ("oficina-rio", "DEMO · Oficina flexible en Zona Río", "oficina", "renta", "activa", "31000.00", "Tijuana", "Zona Río", None, 2, 3, "145", None, "camila.ramos", False, "Recepción, sala de juntas y estacionamiento para clientes."),
            ("local-otay", "DEMO · Local comercial en Calzada Independencia", "comercial", "renta", "activa", "42000.00", "Mexicali", "Calzada Independencia", None, 1, 8, "190", None, "diego.mendoza", True, "Frente a avenida principal de Mexicali, ideal para showroom o restaurante."),
            ("casa-chapultepec", "DEMO · Casa familiar en Chapultepec", "casa", "venta", "reservada", "6900000.00", "Tijuana", "Chapultepec", 4, 3, 2, "260", "310", "sofia.soto", False, "Reservada mientras concluye validación documental."),
            ("depa-hipodromo", "DEMO · Departamento para remodelar en Cataviña", "departamento", "venta", "borrador", "1950000.00", "Mexicali", "Cataviña", 2, 1, 1, "84", None, "mateo.ruiz", False, "Captación reciente en Mexicali; pendiente de fotografías y documentación."),
            ("casa-lomas", "DEMO · Casa con jardín en Lomas de Agua Caliente", "casa", "venta", "activa", "8400000.00", "Tijuana", "Lomas de Agua Caliente", 4, 4, 3, "335", "510", "camila.ramos", True, "Jardín amplio, cuarto de servicio y acabados premium."),
            ("terreno-rosarito", "DEMO · Terreno de inversión en Rosarito", "terreno", "venta", "archivada", "780000.00", "Playas de Rosarito", "Primo Tapia", None, None, None, None, "300", "diego.mendoza", False, "Inventario archivado por solicitud del propietario."),
            ("casa-cerrada", "DEMO · Casa cerrada en Villafontana", "casa", "venta", "activa", "2780000.00", "Mexicali", "Villafontana", 3, 2, 2, "152", "180", "sofia.soto", False, "Operación de venta en Mexicali concretada en el historial demo."),
            ("depa-cerrado", "DEMO · Departamento cerrado en Centro Cívico", "departamento", "renta", "activa", "18000.00", "Mexicali", "Centro Cívico", 2, 1, 1, "76", None, "mateo.ruiz", False, "Renta anterior en Mexicali anulada: la publicación no se reactiva automáticamente."),
        )
        properties = {}
        for key, title, type, operation, status, price, city, neighborhood, bedrooms, bathrooms, parking, area, land_area, advisor, is_public, description in definitions:
            defaults = {
                    "description": description, "type": type, "operation": operation, "status": status, "price": Decimal(price), "currency": "MXN", "country": "México", "state": "Baja California", "city": city, "neighborhood": neighborhood,
                    "address": f"Dirección privada de {neighborhood}, {city}", "public_location": f"{neighborhood}, {city}", "bedrooms": bedrooms, "bathrooms": bathrooms, "parking_spaces": parking, "area_m2": Decimal(area) if area else None, "land_area_m2": Decimal(land_area) if land_area else None,
                    "features": ["Visita con cita previa"], "advisor": users[advisor], "is_public": is_public,
            }
            old_clean_title = title.removeprefix("DEMO · ")
            clean_title = f"{old_clean_title}, {city}"
            property = Property.objects.filter(title__in=(title, *legacy_titles.get(key, ()))).first()
            if not property:
                property = Property.objects.filter(title__in=(clean_title, old_clean_title), advisor=users[advisor]).first()
            if property:
                if property.title != clean_title:
                    property.title = clean_title
                    property.save(update_fields=("title", "updated_at"))
            else:
                property = Property.objects.create(title=clean_title, **defaults)
            self.ensure_cover(property, key)
            properties[key] = property
        return properties

    def ensure_cover(self, property, key):
        # Retira únicamente registros de las antiguas portadas generadas por esta semilla.
        for media in property.media.filter(is_cover=True):
            name = Path(media.file.name).name
            if name.startswith(f"demo-{key}") and name.endswith(".svg") and media.alt_text.startswith(("Imagen de demostración:", "Imagen de ")):
                media.delete()

    def load_photo_definitions(self):
        root = Path(__file__).resolve().parents[2] / "seed_photos"
        try:
            definitions = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            if not isinstance(definitions, list) or not definitions:
                raise ValueError("El manifiesto de fotografías está vacío o no es una lista.")
            for item in definitions:
                if not item["photos"]:
                    raise ValueError(f"No hay fotografías para {item['key']}.")
                for name in item["photos"]:
                    photo = root / item["key"] / name
                    if not photo.is_file():
                        raise ValueError(f"Falta la fotografía {photo}.")
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CommandError(f"No se puede cargar la semilla de fotografías: {error}") from error
        return definitions

    def seed_photographed_properties(self, users):
        root = Path(__file__).resolve().parents[2] / "seed_photos"
        definitions = self.photo_definitions
        for index, item in enumerate(definitions):
            key, title = item["key"], item["title"]
            city, neighborhood = item["city"], item["neighborhood"]
            price = Decimal(item["price"]) if item["price"] != "0" else Decimal(2250000 + index * 137500)
            existing = Property.objects.filter(media__file__contains=f"seed-{key}-").distinct().first()
            if legacy_title := item.get("legacy_title"):
                if existing and existing.title == legacy_title and not Property.objects.filter(title=title, advisor=existing.advisor).exclude(pk=existing.pk).exists():
                    existing.title = title
                    existing.save(update_fields=("title",))
                    for media in existing.media.filter(file__contains=f"seed-{key}-"):
                        prefix = f"{legacy_title} - foto "
                        if media.alt_text.startswith(prefix) and media.alt_text[len(prefix):].isdigit():
                            media.alt_text = f"{title} - foto {media.alt_text[len(prefix):]}"
                            media.save(update_fields=("alt_text",))
            property = existing
            if not property:
                residential = item["kind"] in ("casa", "departamento")
                property, _ = Property.objects.get_or_create(title=title, advisor=users[item["advisor"]], defaults={
                    "description": "Fotografías de la propiedad. Precio, características y tipo de operación de ejemplo; confirmar antes de publicar.", "type": item["kind"],
                    "operation": item["operation"], "status": Property.Status.ACTIVE, "price": price,
                    "currency": "MXN", "country": "México", "state": "Baja California", "city": city,
                    "neighborhood": neighborhood, "public_location": f"{neighborhood}, {city}" if city != "Por confirmar" else neighborhood, "is_public": False,
                    "bedrooms": 2 + index % 4 if residential else None,
                    "bathrooms": 1 + index % 3 if residential else (1 if item["kind"] in ("oficina", "comercial") else None),
                    "parking_spaces": 1 + index % 3 if residential else None,
                    "area_m2": Decimal(85 + index * 7) if residential else None,
                    "land_area_m2": Decimal(130 + index * 9) if item["kind"] in ("casa", "terreno") else None,
                    "features": (["Cocina integral", "Patio", "Acceso controlado"] if index % 2 == 0 else ["Terraza", "Estacionamiento", "Cerca de servicios"]) if residential else ["Ubicación accesible"],
                })
            photos = [root / key / name for name in item["photos"]]
            if not photos:
                raise RuntimeError(f"Faltan fotografías de semilla para {key} en {root}.")
            for photo_index, photo in enumerate(photos):
                if not photo.is_file():
                    raise RuntimeError(f"Falta la fotografía de semilla {photo}.")
                filename = f"seed-{key}-{photo.stem}.webp"
                existing_media = property.media.filter(file__endswith=filename).first()
                if existing_media:
                    if not existing_media.file.storage.exists(existing_media.file.name):
                        existing_media.file.save(filename, ContentFile(photo.read_bytes()), save=True)
                    continue
                media = PropertyMedia(property=property, alt_text=f"{title} - foto {photo_index + 1}", sort_order=photo_index,
                                      is_cover=not property.media.filter(is_cover=True).exists())
                media.file.save(filename, ContentFile(photo.read_bytes()), save=True)
        return len(definitions)

    def seed_access_requests(self, users):
        for name, email, phone, status in (
            ("Paola Cárdenas", "paola.cardenas@example.test", "+52 664 555 0130", "pendiente"),
            ("Emilio Salazar", "emilio.salazar@example.test", "+52 686 555 0131", "pendiente"),
            ("Natalia Ríos", "natalia.rios@example.test", "+52 664 555 0132", "rechazada"),
            ("Camila Ramos", "camila.ramos@example.test", "+52 664 555 0102", "aprobada"),
        ):
            AccessRequest.objects.get_or_create(email=email, defaults={"name": name, "phone": phone, "requested_role": User.Role.ADVISOR, "comments": "Experiencia en atención inmobiliaria en Baja California.", "privacy_accepted": True, "status": status, "reviewed_by": users["admin.demo"] if status != "pendiente" else None, "reviewed_at": timezone.now() if status != "pendiente" else None})

    def seed_photographed_interests(self, contacts):
        listings = list(Property.objects.filter(status=Property.Status.ACTIVE, media__file__contains="seed-").distinct().order_by("title")[:8])
        keys = ("andrea-vega", "bruno-castro", "carla-lopez", "gabriela-ruiz", "hector-solis", "ines-bernal")
        for index, property in enumerate(listings):
            PropertyInterest.objects.get_or_create(contact=contacts[keys[index % len(keys)]], property=property, defaults={"note": "Solicitó información y fotografías para comparar opciones."})

    def seed_contacts(self, users, sources):
        definitions = (
            ("andrea-vega", "Andrea Vega", "+52 664 555 1001", "andrea.vega@example.test", "prospecto", "camila.ramos", "sitio_web", "Pidió alternativas de compra en Cacho y Zona Río."),
            ("bruno-castro", "Bruno Castro", "+52 664 555 1002", "bruno.castro@example.test", "cliente_activo", "diego.mendoza", "recomendacion", "Busca oficina en renta para su despacho."),
            ("carla-lopez", "Carla López", "+52 664 555 1003", "carla.lopez@example.test", "cliente_activo", "sofia.soto", "redes_sociales", "Interesada en renta amueblada cerca del mar."),
            ("daniel-rocha", "Daniel Rocha", "+52 664 555 1004", "daniel.rocha@example.test", "cliente_cerrado", "sofia.soto", "contacto_personal", "Compra concluida de casa familiar."),
            ("elena-prado", "Elena Prado", "+52 664 555 1005", "elena.prado@example.test", "perdido", "mateo.ruiz", "portales", "Eligió un inmueble fuera del inventario."),
            ("fernando-gil", "Fernando Gil", "+52 664 555 1006", "fernando.gil@example.test", "inactivo", "camila.ramos", "guardia", "Sin respuesta tras varios intentos documentados."),
            ("gabriela-ruiz", "Gabriela Ruiz", "+52 664 555 1007", "gabriela.ruiz@example.test", "prospecto", "diego.mendoza", "sitio_web", "Solicitó ficha del local comercial en Mexicali."),
            ("hector-solis", "Héctor Solís", "+52 664 555 1008", "hector.solis@example.test", "cliente_activo", "mateo.ruiz", "recomendacion", "Quiere invertir en tierra al oriente de Mexicali."),
            ("ines-bernal", "Inés Bernal", "+52 664 555 1009", "ines.bernal@example.test", "prospecto", "sofia.soto", "redes_sociales", "Agendó una visita para casa reservada."),
            ("jorge-luna", "Jorge Luna", "+52 664 555 1010", "jorge.luna@example.test", "cliente_cerrado", "mateo.ruiz", "contacto_personal", "Renta cerrada posteriormente anulada por documentación."),
            ("karla-ortiz", "Karla Ortiz", "+52 664 555 1011", "karla.ortiz@example.test", "prospecto", None, "sitio_web", "Consulta entrante sin asignar; debe aparecer para gestión."),
            ("leonardo-paz", "Leonardo Paz", "+52 664 555 1012", "leonardo.paz@example.test", "cliente_activo", "camila.ramos", "otro", "Propietario interesado en una captación."),
        )
        contacts = {}
        for key, name, phone, email, status, advisor, source, notes in definitions:
            contact, _ = Contact.objects.get_or_create(phone=phone, defaults={"name": name, "email": email, "status": status, "advisor": users[advisor] if advisor else None, "source": sources[source], "notes": notes})
            contacts[key] = contact
        return contacts

    def seed_relationships(self, contacts, properties, users, reference_day):
        for contact_key, property_key, note in (
            ("andrea-vega", "casa-centro", "Comparando opciones de 3 recámaras."), ("andrea-vega", "depa-rio", "Desea conocer amenidades y cuota de mantenimiento."), ("bruno-castro", "oficina-rio", "Requiere espacio para 12 personas."), ("carla-lopez", "loft-playas", "Pregunta si aceptan mascota pequeña."), ("gabriela-ruiz", "local-otay", "Necesita validar uso de suelo en Mexicali."), ("hector-solis", "terreno-santa-fe", "Solicita proyección de plusvalía en Mexicali."), ("ines-bernal", "casa-chapultepec", "Segunda visita con su familia."), ("karla-ortiz", "casa-centro", "Consulta pública inicial."),
        ):
            PropertyInterest.objects.get_or_create(contact=contacts[contact_key], property=properties[property_key], defaults={"note": note})
        for contact_key, activity_type, content, offset, user_key in (
            ("andrea-vega", "llamada", "Llamada de descubrimiento: presupuesto y zonas confirmados.", -4, "camila.ramos"), ("andrea-vega", "nota", "Enviar comparativo antes de la visita.", -2, "camila.ramos"), ("bruno-castro", "correo", "Se compartieron planos y condiciones de renta.", -3, "diego.mendoza"), ("carla-lopez", "nota", "Cliente prefiere contrato anual y entrada en diciembre.", -1, "sofia.soto"), ("elena-prado", "cambio_estado", "Marcado como perdido después de confirmar operación externa.", -12, "mateo.ruiz"), ("fernando-gil", "llamada", "Tercer intento sin respuesta; se desactiva el seguimiento.", -21, "camila.ramos"), ("leonardo-paz", "nota", "Pendiente visita de captación y valuación inicial.", -1, "camila.ramos"),
        ):
            ContactActivity.objects.get_or_create(contact=contacts[contact_key], type=activity_type, content=content, defaults={"occurred_at": self.moment(reference_day, offset, 11), "created_by": users[user_key]})
        for contact_key, user_key, offset, note, status in (
            ("andrea-vega", "camila.ramos", 1, "Enviar comparativo de propiedades antes de las 18:00.", "pendiente"), ("bruno-castro", "diego.mendoza", 2, "Confirmar visita a la oficina con socio.", "pendiente"), ("carla-lopez", "sofia.soto", 0, "Validar documentos para solicitud de renta.", "pendiente"), ("gabriela-ruiz", "diego.mendoza", -1, "Compartir ficha técnica del local.", "pendiente"), ("hector-solis", "mateo.ruiz", 4, "Revisar propuesta de inversión en terrenos.", "pendiente"), ("ines-bernal", "sofia.soto", -2, "Seguimiento posterior a segunda visita.", "completado"),
        ):
            FollowUp.objects.get_or_create(contact=contacts[contact_key], note=note, defaults={"assigned_to": users[user_key], "due_at": self.moment(reference_day, offset, 10), "status": status, "completed_at": self.moment(reference_day, -1, 16) if status == FollowUp.Status.COMPLETED else None, "completed_by": users[user_key] if status == FollowUp.Status.COMPLETED else None})

    def seed_appointments(self, contacts, properties, users, sources, reference_day):
        definitions = (
            ("andrea-vega", "casa-centro", "camila.ramos", "sitio_web", "visita", "confirmada", 1, 11, "Visita confirmada; llegará con su pareja.", ""), ("bruno-castro", "oficina-rio", "diego.mendoza", "recomendacion", "visita", "programada", 3, 16, "Visita con socio y responsable administrativo.", ""), ("carla-lopez", "loft-playas", "sofia.soto", "redes_sociales", "visita", "completada", -3, 12, "Le gustó el inmueble; enviará documentación para renta.", "Resultado registrado en historial."), ("leonardo-paz", None, "camila.ramos", "otro", "captacion", "programada", 2, 10, "Visita de captación para evaluar vivienda.", ""), ("gabriela-ruiz", "local-otay", "diego.mendoza", "sitio_web", "visita", "no_asistio", -2, 17, "No asistió; pidió reagendar su visita a Mexicali.", ""), ("ines-bernal", "casa-chapultepec", "sofia.soto", "redes_sociales", "visita", "cancelada", -1, 14, "Cancelada por conflicto de horario.", ""), ("hector-solis", "terreno-santa-fe", "mateo.ruiz", "recomendacion", "visita", "programada", 5, 9, "Recorrido de lote y explicación de servicios en Mexicali.", ""),
            ("andrea-vega", "depa-rio", "camila.ramos", "portales", "cierre", "confirmada", 6, 12, "Revisión de documentos para firma.", ""),
            ("leonardo-paz", "casa-lomas", "camila.ramos", "contacto_personal", "otro", "programada", 8, 13, "Reunión para revisar la valuación.", ""),
        )
        for contact_key, property_key, advisor_key, source_key, purpose, status, offset, hour, notes, result in definitions:
            appointment, created = Appointment.objects.get_or_create(contact=contacts[contact_key], notes=notes, defaults={"property": properties[property_key] if property_key else None, "advisor": users[advisor_key], "source": sources[source_key], "purpose": purpose, "status": "programada" if status == "completada" else status, "starts_at": self.moment(reference_day, offset, hour), "ends_at": self.moment(reference_day, offset, hour + 1), "created_by": users["gerencia.demo"]})
            if created and status == Appointment.Status.COMPLETED:
                complete_appointment(appointment=appointment, actor=users[advisor_key], result=result, next_follow_up_at=self.moment(reference_day, 1, 15), follow_up_note="Continuar proceso después de visita de renta.")

    def seed_closings(self, contacts, properties, users, reference_day):
        for property_key, contact_key, advisor_key, operation, amount, percentage, commission_status, offset, should_void in (
            ("casa-cerrada", "daniel-rocha", "sofia.soto", "venta", "2780000.00", "5.00", "pendiente", -18, False),
            ("depa-cerrado", "jorge-luna", "mateo.ruiz", "renta", "18000.00", "10.00", "reportada_pagada", -35, True),
        ):
            property = properties[property_key]
            closing = Closing.objects.filter(property=property).first()
            if not closing:
                closing = register_closing(data={"property": property, "contact": contacts[contact_key], "advisor": users[advisor_key], "operation": operation, "closed_on": reference_day + timedelta(days=offset), "amount": Decimal(amount), "currency": "MXN", "notes": "Cierre generado como dato sintético de demostración.", "commission": {"percentage": Decimal(percentage), "status": commission_status, "agent_share_percentage": Decimal("60")}}, actor=users["gerencia.demo"])
                if should_void:
                    void_closing(closing=closing, actor=users["gerencia.demo"])

    def seed_dashboard_examples(self, contacts, users, sources, reference_day):
        advisors = ("camila.ramos", "diego.mendoza", "sofia.soto", "mateo.ruiz")
        contact_keys = ("andrea-vega", "bruno-castro", "carla-lopez", "hector-solis", "gabriela-ruiz", "ines-bernal")
        neighborhoods = ("Cacho", "Zona Río", "Otay", "La Mesa", "Santa Fe", "Playas de Tijuana")
        for index, neighborhood in enumerate(neighborhoods):
            advisor = users[advisors[index % len(advisors)]]
            contact = contacts[contact_keys[index]]
            operation = "renta" if index in (2, 5) else "venta"
            currency = "USD" if index == 4 else "MXN"
            amount = Decimal(18000 + index * 1800 if operation == "renta" else 240000 if currency == "USD" else 2200000 + index * 475000)
            title = f"Casa en {neighborhood}, Tijuana"
            old_title = f"{title} (operación histórica)"
            property = Property.objects.filter(title=old_title, advisor=advisor).first()
            if property:
                property.title = title
                property.save(update_fields=("title",))
                property.closings.filter(notes="Operación histórica de muestra.").update(notes="Operación de compraventa registrada.")
            else:
                property, _ = Property.objects.get_or_create(title=title, advisor=advisor, defaults={
                    "type": "casa", "operation": operation, "status": Property.Status.ACTIVE,
                    "price": amount, "currency": currency,
                    "city": "Tijuana", "state": "Baja California", "neighborhood": neighborhood,
                })
            if not Closing.objects.filter(property=property).exists():
                month_index = reference_day.year * 12 + reference_day.month - 1 - index
                year, month = divmod(month_index, 12)
                closed_on = reference_day.replace(year=year, month=month + 1, day=min(reference_day.day, 10))
                percentage = (Decimal("4"), Decimal("5"), Decimal("10"), None, Decimal("3.5"), Decimal("8"))[index]
                closing = register_closing(data={"property": property, "contact": contact, "advisor": advisor, "operation": property.operation, "closed_on": closed_on, "amount": property.price, "currency": property.currency, "notes": "Operación registrada con cliente y propiedad vinculados.", "commission": {"percentage": percentage, "agent_share_percentage": Decimal(str(50 + (index % 3) * 10)) if percentage is not None else None}}, actor=users["gerencia.demo"])
                if index % 3 == 1:
                    closing.commission.status = CommissionEstimate.Status.REPORTED_PAID
                    closing.commission.payment_confirmed_at = self.moment(closed_on, 0, 12)
                    closing.commission.payment_confirmed_by = users["gerencia.demo"]
                    closing.commission.save()
        available_properties = list(Property.objects.filter(status=Property.Status.ACTIVE).order_by("title"))
        for index in range(18):
            advisor = users[advisors[index % len(advisors)]]
            contact = contacts[contact_keys[index % len(contact_keys)]]
            note = f"Visita de seguimiento {index + 1}."
            offset = index - 10
            Appointment.objects.get_or_create(contact=contact, notes=note, defaults={
                "advisor": advisor, "source": sources["recomendacion"], "purpose": Appointment.Purpose.VISIT,
                "property": available_properties[index % len(available_properties)] if available_properties else None,
                "status": Appointment.Status.COMPLETED if offset < 0 else Appointment.Status.SCHEDULED,
                "starts_at": timezone.make_aware(datetime.combine(reference_day + timedelta(days=offset), time(11)), ZoneInfo("America/Tijuana")),
                "ends_at": timezone.make_aware(datetime.combine(reference_day + timedelta(days=offset), time(12)), ZoneInfo("America/Tijuana")),
                "result": "Visita realizada." if offset < 0 else "", "created_by": users["gerencia.demo"],
            })
        return len(neighborhoods)

    def seed_extended_portfolio(self, users, sources, reference_day):
        # Operaciones con inmuebles históricos propios para probar periodos y permisos.
        examples = (
            ("Isabel Navarro", "Lomas del Sol", "Tijuana", "camila.ramos", "venta", "MXN", "3780000", 0, "4", "60", "pendiente"),
            ("Hugo Valencia", "Los Pinos", "Mexicali", "diego.mendoza", "renta", "MXN", "22000", 2, "8", "55", "confirmada"),
            ("Cecilia Tapia", "Colinas de Chapultepec", "Tijuana", "sofia.soto", "venta", "USD", "295000", 3, "5", "65", "pendiente"),
            ("Roberto Ochoa", "Villa Verde", "Mexicali", "mateo.ruiz", "venta", "MXN", "2750000", 4, "4.5", "50", "reportada_pagada"),
            ("Mónica Barrera", "Estero Beach", "Ensenada", "camila.ramos", "renta", "USD", "1650", 5, "10", "60", "pendiente"),
            ("Arturo Montaño", "Misión del Mar", "Playas de Rosarito", "diego.mendoza", "venta", "MXN", "4150000", 7, "5", "55", "confirmada"),
            ("Patricia Nájera", "Las Palmas", "Tijuana", "sofia.soto", "venta", "MXN", "5480000", 12, "4", "70", "pendiente"),
            ("Sergio Olmos", "Independencia", "Mexicali", "mateo.ruiz", "renta", "MXN", "18500", 27, "8", "50", "reportada_pagada"),
            ("María Fernanda Acosta", "Valle del Rubí", "Tijuana", "camila.ramos", "venta", "MXN", "3150000", 1, "4.5", "60", "pendiente"),
            ("Ricardo Zúñiga", "Jardines del Lago", "Mexicali", "diego.mendoza", "renta", "MXN", "19500", 6, "10", "50", "reportada_pagada"),
            ("Lucía Paredes", "Costa Azul", "Ensenada", "sofia.soto", "venta", "USD", "265000", 20, "5", "65", "confirmada"),
            ("Daniela Valdez", "Colinas de California", "Tijuana", "mateo.ruiz", "venta", "MXN", "4650000", 45, "4", "55", "pendiente"),
            ("Omar Beltrán", "Nueva Ensenada", "Ensenada", "camila.ramos", "renta", "USD", "1400", 100, "8", "60", "confirmada"),
            ("Alejandra Cota", "Villa Fontana", "Mexicali", "diego.mendoza", "venta", "MXN", "2350000", 185, None, None, "pendiente"),
            ("Javier Murillo", "Real del Mar", "Tijuana", "sofia.soto", "venta", "USD", "380000", 270, "3.5", "70", "reportada_pagada"),
            ("Renata Fuentes", "Baja del Mar", "Playas de Rosarito", "mateo.ruiz", "renta", "MXN", "24000", 365, "8", "50", "pendiente"),
            ("Luis Fernando Ibarra", "Chapultepec", "Ensenada", "camila.ramos", "venta", "MXN", "5280000", 450, "5", "60", "confirmada"),
            ("Adriana Meza", "Residencias Imperiales", "Mexicali", "diego.mendoza", "venta", "MXN", "2980000", 550, "4", "55", "pendiente"),
            ("Mauricio Arce", "El Soler", "Tijuana", "sofia.soto", "renta", "MXN", "16500", 700, "10", "65", "reportada_pagada"),
            ("Verónica Ceseña", "Primo Tapia", "Playas de Rosarito", "mateo.ruiz", "venta", "USD", "195000", 800, "5", "50", "pendiente"),
        )
        source_names = ("recomendacion", "sitio_web", "guardia", "redes_sociales", "portales", "contacto_personal")
        for index, (name, neighborhood, city, agent, operation, currency, amount, days, percentage, share, payment) in enumerate(examples):
            advisor = users[agent]
            phone = f"+52 664 555 {1100 + index}"
            contact, _ = Contact.objects.get_or_create(phone=phone, defaults={
                "name": name, "email": f"{slugify(name).replace('-', '.')}@example.test", "advisor": advisor,
                "source": sources[source_names[index % len(source_names)]], "status": Contact.Status.CLOSED_CLIENT,
                "notes": f"Operación de {operation} en {neighborhood}; se conservan los datos de seguimiento.",
            })
            title = f"Casa en {neighborhood}, {city}"
            property, created = Property.objects.get_or_create(title=title, advisor=advisor, defaults={
                "type": Property.Type.HOUSE, "operation": operation, "status": Property.Status.ACTIVE,
                "price": Decimal(amount), "currency": currency, "city": city, "state": "Baja California",
                "neighborhood": neighborhood, "public_location": f"{neighborhood}, {city}",
                "bedrooms": 2 + index % 4, "bathrooms": 1 + index % 3, "parking_spaces": index % 3,
                "area_m2": Decimal(95 + index * 12), "land_area_m2": Decimal(140 + index * 15),
                "description": "Información de referencia para una operación registrada en Baja California.",
                "features": ["Estacionamiento", "Cerca de servicios"] if index % 2 else ["Patio", "Cocina integral"],
            })
            if created:
                closing = register_closing(data={"property": property, "contact": contact, "advisor": advisor,
                    "operation": operation, "closed_on": reference_day - timedelta(days=days), "amount": Decimal(amount),
                    "currency": currency, "notes": "Operación concluida y documentada.",
                    "commission": {"percentage": Decimal(percentage) if percentage else None,
                        "agent_share_percentage": Decimal(share) if share else None,
                        "status": CommissionEstimate.Status.REPORTED_PAID if payment in ("reportada_pagada", "confirmada") else CommissionEstimate.Status.PENDING}}, actor=users["gerencia.demo"])
                if payment == "confirmada":
                    closing.commission.payment_confirmed_at = self.moment(reference_day, -days, 12)
                    closing.commission.payment_confirmed_by = users["gerencia.demo"]
                    closing.commission.save()
            PropertyInterest.objects.get_or_create(contact=contact, property=property, defaults={"note": "Propiedad asociada a la operación."})
            ContactActivity.objects.get_or_create(contact=contact, type=ContactActivity.Type.NOTE, content="Se revisaron las condiciones de la operación.", defaults={"occurred_at": self.moment(reference_day, -days, 10), "created_by": advisor})

    def seed_additional_inventory(self, users):
        entries = (
            ("Bodega en El Florido, Tijuana", "otro", "renta", "activa", "camila.ramos", "Tijuana", "El Florido", "48000"),
            ("Departamento en Centro, Mexicali", "departamento", "renta", "reservada", "diego.mendoza", "Mexicali", "Centro", "16500"),
            ("Casa en Valle Dorado, Ensenada", "casa", "venta", "borrador", "sofia.soto", "Ensenada", "Valle Dorado", "2850000"),
        )
        for title, kind, operation, status, advisor, city, neighborhood, price in entries:
            Property.objects.get_or_create(title=title, advisor=users[advisor], defaults={
                "type": kind, "operation": operation, "status": status, "price": Decimal(price), "currency": "MXN",
                "city": city, "state": "Baja California", "neighborhood": neighborhood,
                "public_location": f"{neighborhood}, {city}", "description": "Ficha de ejemplo para seguimiento interno.",
                "bedrooms": 2 if kind in ("casa", "departamento") else None,
                "bathrooms": 1, "parking_spaces": 1, "area_m2": Decimal("120"),
                "features": ["Acceso a servicios", "Estacionamiento"],
            })

    @staticmethod
    def moment(reference_day, offset, hour):
        return timezone.make_aware(datetime.combine(reference_day + timedelta(days=offset), time(hour=hour)))
