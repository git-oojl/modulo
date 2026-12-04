import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AgentProfile, AgentsApiService } from '../../data-access/agents-api.service';
import { forkJoin } from 'rxjs';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';
import { ContactsApiService, ContactDto } from '../../../contacts/data-access/contacts-api.service';
import { ClosingsApiService, ClosingDto } from '../../../closings/data-access/closings-api.service';
import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { formatMoney } from '../../../../shared/formatting/format-number';

@Component({
  selector: 'app-agent-detail-page',
  imports: [RouterLink, DisplayLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './agent-detail-page.component.html',
  styleUrl: './agent-detail-page.component.scss',
})
export class AgentDetailPageComponent {
  readonly formatMoney = formatMoney;
  private readonly api = inject(AgentsApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly propertiesApi = inject(PropertiesApiService);
  private readonly contactsApi = inject(ContactsApiService);
  private readonly closingsApi = inject(ClosingsApiService);
  readonly agent = signal<AgentProfile | null>(null);
  readonly error = signal('');
  readonly properties = signal<PropertyDto[]>([]); readonly contacts = signal<ContactDto[]>([]); readonly closings = signal<ClosingDto[]>([]);
  readonly loadingWork = signal(true); readonly workError = signal('');
  cover(property: PropertyDto): string | null { return (property.media.find(item => item.is_cover) ?? property.media.find(item => !/\.pdf(?:[?#]|$)/i.test(item.file)))?.file ?? null; }
  constructor() {
    const id = this.route.snapshot.paramMap.get('id');
    if (!id) return;
    this.api.get(id).subscribe({ next: item => this.agent.set(item), error: () => this.error.set('No se pudo cargar el agente.') });
    forkJoin({ properties: this.propertiesApi.list({ advisor: id }), contacts: this.contactsApi.list({ advisor: id }), closings: this.closingsApi.list({ advisor: id }) }).subscribe({
      next: data => { this.properties.set(data.properties.results); this.contacts.set(data.contacts.results); this.closings.set(data.closings.results); this.loadingWork.set(false); },
      error: () => { this.workError.set('No se pudo cargar la actividad del agente.'); this.loadingWork.set(false); },
    });
  }
}
