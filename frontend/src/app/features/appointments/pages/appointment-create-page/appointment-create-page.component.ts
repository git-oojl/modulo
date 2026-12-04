import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';
import { ActivatedRoute, Router } from '@angular/router';
import { AppointmentsApiService } from '../../data-access/appointments-api.service';
import { ContactsApiService, ContactDto } from '../../../contacts/data-access/contacts-api.service';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { UserReference } from '../../../../core/api/api.models';
import { AuthService } from '../../../../core/auth/auth.service';

@Component({
  selector: 'app-appointment-create-page',
  standalone: true,
  imports: [CommonModule, FormsModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './appointment-create-page.component.html',
  styleUrl: './appointment-create-page.component.scss',
})
export class AppointmentCreatePageComponent {
  private readonly api = inject(AppointmentsApiService);
  private readonly contactsApi = inject(ContactsApiService);
  private readonly propertiesApi = inject(PropertiesApiService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  readonly agents = signal<UserReference[]>([]);
  readonly saving = signal(false);
  readonly contacts = signal<ContactDto[]>([]);
  readonly properties = signal<PropertyDto[]>([]);
  readonly error = signal('');
  form = { contact: '', property: '', advisor_id: '', starts_at: '', ends_at: '', purpose: 'visita' as const, notes: '' };
  constructor() {
    this.form.contact = this.route.snapshot.queryParamMap.get('contact') ?? '';
    this.contactsApi.list().subscribe({ next: ({ results }) => this.contacts.set(results), error: () => this.error.set('No se pudieron cargar los contactos.') });
    this.propertiesApi.list({ status: 'activa' }).subscribe({ next: ({ results }) => this.properties.set(results), error: () => this.error.set('No se pudieron cargar las propiedades.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los asesores.') });
  }
  guardarCita(): void {
    if (!this.form.contact || !this.form.starts_at) { this.error.set('Contacto y fecha son obligatorios.'); return; }
    if (this.saving()) return;
    if (this.form.ends_at && new Date(this.form.ends_at) <= new Date(this.form.starts_at)) { this.error.set('La hora de término debe ser posterior al inicio.'); return; }
    this.saving.set(true); this.error.set('');
    this.api.create({ contact: this.form.contact, property: this.form.property || null, starts_at: new Date(this.form.starts_at).toISOString(), ends_at: this.form.ends_at ? new Date(this.form.ends_at).toISOString() : null, advisor_id: this.form.advisor_id || undefined, purpose: this.form.purpose, notes: this.form.notes }).subscribe({ next: (appointment) => void this.router.navigate(['/app/citas', appointment.id]), error: () => { this.saving.set(false); this.error.set('No se pudo guardar la cita. Revisa los datos e inténtalo nuevamente.'); } });
  }
  cancelar(): void { void this.router.navigate(['/app/citas']); }
}
