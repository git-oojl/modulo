import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { ContactsApiService, ContactDto, ContactPayload } from '../../data-access/contacts-api.service';
import { OrganizationApiService, LeadSourceDto } from '../../../settings/data-access/organization-api.service';
import { UserReference } from '../../../../core/api/api.models';
import { AuthService } from '../../../../core/auth/auth.service';
import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';

@Component({
  selector: 'app-contact-edit-page',
  imports: [FormsModule, RouterLink, DisplayLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './contact-edit-page.component.html',
  styleUrl: './contact-edit-page.component.scss',
})
export class ContactEditPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly contactsApi = inject(ContactsApiService);
  private readonly agentsApi = inject(AgentsApiService);
  private readonly organizationApi = inject(OrganizationApiService);
  private readonly propertiesApi = inject(PropertiesApiService);
  readonly auth = inject(AuthService);

  readonly contactId = this.route.snapshot.paramMap.get('id') ?? '';
  readonly contact = signal<ContactDto | null>(null);
  readonly agents = signal<UserReference[]>([]);
  readonly sources = signal<LeadSourceDto[]>([]);
  readonly error = signal('');
  readonly properties = signal<PropertyDto[]>([]);
  readonly interestSaving = signal(false);
  selectedProperty = '';
  interestNote = '';
  form: ContactPayload = this.emptyForm();

  constructor() {
    if (this.contactId) {
      this.contactsApi.get(this.contactId).subscribe({
        next: (contact) => {
          this.contact.set(contact);
          this.form = {
            name: contact.name,
            phone: contact.phone,
            email: contact.email,
            source: contact.source,
            status: contact.status,
            notes: contact.notes,
            advisor_id: contact.advisor?.id ?? null,
          };
        },
        error: () => this.error.set('No se encontró este contacto.'),
      });
    }
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los asesores.') });
    this.organizationApi.listSources().subscribe({ next: ({ results }) => this.sources.set(results), error: () => this.error.set('No se pudieron cargar las fuentes.') });
    this.propertiesApi.list().subscribe({ next: ({ results }) => this.properties.set(results), error: () => this.error.set('No se pudieron cargar las propiedades.') });
  }

  addInterest(): void {
    if (!this.selectedProperty || this.interestSaving()) return;
    this.interestSaving.set(true); this.error.set('');
    this.contactsApi.addInterest(this.contactId, this.selectedProperty, this.interestNote).subscribe({
      next: (interest) => { this.contact.update(item => item ? { ...item, interests: [...item.interests, interest] } : item); this.selectedProperty = ''; this.interestNote = ''; this.interestSaving.set(false); },
      error: () => { this.interestSaving.set(false); this.error.set('No se pudo vincular la propiedad. Comprueba que no esté ya vinculada.'); },
    });
  }
  removeInterest(id: string): void {
    if (this.interestSaving()) return;
    this.interestSaving.set(true); this.error.set('');
    this.contactsApi.removeInterest(this.contactId, id).subscribe({
      next: () => { this.contact.update(item => item ? { ...item, interests: item.interests.filter(interest => interest.id !== id) } : item); this.interestSaving.set(false); },
      error: () => { this.interestSaving.set(false); this.error.set('No se pudo quitar el interés.'); },
    });
  }

  saveChanges(): void {
    if (!this.contact()) {
      return;
    }

    this.contactsApi.update(this.contactId, this.form).subscribe({
      next: () => void this.router.navigate(['/app/contactos', this.contactId]),
      error: () => this.error.set('No se pudieron guardar los cambios.'),
    });
  }

  private emptyForm(): ContactPayload {
    return {
      name: '',
      phone: '',
      email: '',
      source: null,
      advisor_id: null,
      status: 'prospecto' as const,
      notes: '',
    };
  }
}
