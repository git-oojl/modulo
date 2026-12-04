import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ClosingsApiService } from '../../data-access/closings-api.service';
import { ContactsApiService, ContactDto } from '../../../contacts/data-access/contacts-api.service';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { UserReference } from '../../../../core/api/api.models';
import { AuthService } from '../../../../core/auth/auth.service';

@Component({ selector: 'app-closing-create-page', imports: [FormsModule, RouterLink], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './closing-create-page.component.html', styleUrl: './closing-create-page.component.scss' })
export class ClosingCreatePageComponent {
  private readonly api = inject(ClosingsApiService); private readonly router = inject(Router);
  private readonly contactsApi = inject(ContactsApiService); private readonly propertiesApi = inject(PropertiesApiService);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  readonly error = signal(''); readonly contacts = signal<ContactDto[]>([]); readonly properties = signal<PropertyDto[]>([]);
  readonly agents = signal<UserReference[]>([]); readonly saving = signal(false);
  form = { property: '', contact: '', advisor_id: '', operation: 'venta' as 'venta' | 'renta', closed_on: '', amount: '', currency: 'MXN', percentage: '', agent_share_percentage: '', notes: '' };
  constructor() {
    this.contactsApi.list().subscribe({ next: ({ results }) => this.contacts.set(results), error: () => this.error.set('No se pudieron cargar los contactos.') });
    this.propertiesApi.list().subscribe({ next: ({ results }) => this.properties.set(results.filter((property) => property.status !== 'archivada' && property.status !== 'cerrada' && (this.auth.hasAnyRole(['gerencia', 'administrador']) || property.advisor?.id === this.auth.user()?.id))), error: () => this.error.set('No se pudieron cargar las propiedades.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los agentes.') });
  }
  selectProperty(id: string): void { const property = this.properties().find((item) => item.id === id); if (property) { this.form.operation = property.operation; this.form.currency = property.currency; this.form.advisor_id = property.advisor?.id ?? ''; } }
  save(): void {
    if (!this.form.property || !this.form.contact || !this.form.closed_on || !this.form.amount) { this.error.set('Propiedad, contacto, fecha y monto son obligatorios.'); return; }
    if (this.saving()) return;
    this.saving.set(true); this.error.set('');
    this.api.create({ property: this.form.property, contact: this.form.contact, advisor_id: this.form.advisor_id || undefined, operation: this.form.operation, closed_on: this.form.closed_on, amount: this.form.amount, currency: this.form.currency, notes: this.form.notes, commission: { percentage: this.form.percentage === '' ? null : this.form.percentage, agent_share_percentage: this.form.agent_share_percentage === '' ? null : this.form.agent_share_percentage, status: 'pendiente' } }).subscribe({ next: (item) => void this.router.navigate(['/app/cierres', item.id]), error: (response) => { this.saving.set(false); this.error.set(response.error?.detail || 'No se pudo registrar el cierre. Verifica los datos de la operación.'); } });
  }
}
