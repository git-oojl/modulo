import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ContactsApiService } from '../../data-access/contacts-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { LeadSourceDto, OrganizationApiService } from '../../../settings/data-access/organization-api.service';
import { UserReference } from '../../../../core/api/api.models';
import { AuthService } from '../../../../core/auth/auth.service';
import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
@Component({
  selector: 'app-contact-create-page',
  imports: [FormsModule, RouterLink, DisplayLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './contact-create-page.component.html',
  styleUrl: './contact-create-page.component.scss',
})
export class ContactCreatePageComponent {
  private readonly api = inject(ContactsApiService);
  private readonly router = inject(Router);
  private readonly agentsApi = inject(AgentsApiService);
  private readonly organizationApi = inject(OrganizationApiService);
  readonly auth = inject(AuthService);
  readonly error = signal('');
  readonly saving = signal(false); readonly agents = signal<UserReference[]>([]); readonly sources = signal<LeadSourceDto[]>([]);
  form = { name: '', phone: '', email: '', status: 'prospecto' as const, notes: '', source: null as string | null, advisor_id: null as string | null };
  constructor() {
    this.organizationApi.listSources().subscribe({ next: ({ results }) => this.sources.set(results), error: () => this.error.set('No se pudieron cargar las fuentes.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los agentes.') });
  }
  save(): void { if (this.saving()) return; this.error.set(''); this.saving.set(true); this.api.create(this.form).subscribe({ next: (contact) => void this.router.navigate(['/app/contactos', contact.id]), error: () => { this.saving.set(false); this.error.set('No se pudo guardar el contacto.'); } }); }
}
