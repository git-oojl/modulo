import { ChangeDetectionStrategy, ChangeDetectorRef, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AppointmentsApiService } from '../../data-access/appointments-api.service';
import { ContactsApiService, ContactDto } from '../../../contacts/data-access/contacts-api.service';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { UserReference } from '../../../../core/api/api.models';

@Component({ selector: 'app-appointment-edit-page', imports: [FormsModule, RouterLink], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './appointment-edit-page.component.html', styleUrl: './appointment-edit-page.component.scss' })
export class AppointmentEditPageComponent {
  private readonly api = inject(AppointmentsApiService); private readonly route = inject(ActivatedRoute); private readonly router = inject(Router);
  private readonly contactsApi = inject(ContactsApiService); private readonly propertiesApi = inject(PropertiesApiService); private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  readonly contacts = signal<ContactDto[]>([]); readonly properties = signal<PropertyDto[]>([]); readonly agents = signal<UserReference[]>([]);
  readonly isCompleted = signal(false);
  private readonly changeDetector = inject(ChangeDetectorRef);
  readonly id = this.route.snapshot.paramMap.get('id') ?? ''; readonly error = signal(''); form: any = null;
  private localDate(value: string): string { const date = new Date(value); return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16); }
  constructor() {
    if (this.id) this.api.get(this.id).subscribe({ next: (item) => { this.isCompleted.set(item.status === 'completada'); this.form = { ...item, advisor_id: item.advisor.id, starts_at: this.localDate(item.starts_at), ends_at: item.ends_at ? this.localDate(item.ends_at) : '' }; this.changeDetector.markForCheck(); }, error: () => this.error.set('No se pudo cargar la cita.') });
    this.contactsApi.list().subscribe({ next: data => this.contacts.set(data.results), error: () => this.error.set('No se pudieron cargar los contactos.') });
    this.propertiesApi.list().subscribe({ next: data => this.properties.set(data.results), error: () => this.error.set('No se pudieron cargar las propiedades.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: data => this.agents.set(data.results), error: () => this.error.set('No se pudieron cargar los agentes.') });
  }
  currentAgentUnavailable(): boolean { return !!this.form?.advisor && !this.agents().some(agent => agent.id === this.form.advisor.id); }
  save(): void { if (!this.form) return; const start = new Date(this.form.starts_at); const end = this.form.ends_at ? new Date(this.form.ends_at) : null; if (!Number.isFinite(start.getTime()) || (end && (!Number.isFinite(end.getTime()) || end <= start))) { this.error.set('Revisa la fecha y la hora de término.'); return; } const payload = { purpose: this.form.purpose, starts_at: start.toISOString(), ends_at: end?.toISOString() || null, notes: this.form.notes, status: this.form.status, ...(this.form.status !== 'completada' ? { contact: this.form.contact, property: this.form.property || null, ...(this.auth.hasAnyRole(['gerencia', 'administrador']) ? { advisor_id: this.form.advisor_id } : {}) } : {}) }; this.api.update(this.id, payload).subscribe({ next: () => void this.router.navigate(['/app/citas', this.id]), error: () => this.error.set('No se pudo guardar los cambios.') }); }
}
