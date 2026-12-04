import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AgentProfile, AgentsApiService } from '../../data-access/agents-api.service';
import { forkJoin } from 'rxjs';
import { PropertiesApiService, PropertyDto } from '../../../properties/data-access/properties-api.service';
import { ContactsApiService, ContactDto } from '../../../contacts/data-access/contacts-api.service';
import { ClosingsApiService, ClosingDto } from '../../../closings/data-access/closings-api.service';

@Component({
  selector: 'app-agent-detail-page',
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<main class="record-page"><a class="back" routerLink="/app/asesores">← Volver a agentes</a>@if (agent(); as item) {
    <header class="header"><div><h1>{{ item.display_name }}</h1><div class="tags"><span class="tag">Agente</span></div></div></header>
    <div class="layout"><div class="stack">
      <section class="card"><h2 class="label">Propiedades asignadas</h2>@if (loadingWork()) { <p>Cargando…</p> } @else if (workError()) { <p>{{ workError() }}</p> } @else { @for (property of properties().slice(0, 5); track property.id) { <p><a [routerLink]="['/app/propiedades', property.id]">{{ property.title }}</a></p> } @empty { <p>Sin propiedades asignadas.</p> } @if (properties().length > 5) { <p>Y {{ properties().length - 5 }} más.</p> } }</section>
      <section class="card"><h2 class="label">Contactos asignados</h2>@if (loadingWork()) { <p>Cargando…</p> } @else if (workError()) { <p>{{ workError() }}</p> } @else { @for (contact of contacts().slice(0, 5); track contact.id) { <p><a [routerLink]="['/app/contactos', contact.id]">{{ contact.name }}</a></p> } @empty { <p>Sin contactos asignados.</p> } @if (contacts().length > 5) { <p>Y {{ contacts().length - 5 }} más.</p> } }</section>
      <section class="card"><h2 class="label">Cierres</h2>@if (loadingWork()) { <p>Cargando…</p> } @else if (workError()) { <p>{{ workError() }}</p> } @else { @for (closing of closings().slice(0, 5); track closing.id) { <p><a [routerLink]="['/app/cierres', closing.id]">{{ closing.property_detail?.title || 'Ver cierre' }}</a> · {{ closing.closed_on }}</p> } @empty { <p>Sin cierres registrados.</p> } @if (closings().length > 5) { <p>Y {{ closings().length - 5 }} más.</p> } }</section>
    </div><aside class="stack"><section class="card"><h2 class="label">Correo</h2><p class="value">{{ item.email || 'Sin correo' }}</p></section><section class="card"><h2 class="label">Teléfono</h2><p class="value">{{ item.phone || 'Sin teléfono' }}</p></section><section class="card"><h2 class="label">Cédula o licencia</h2><p class="value">{{ item.license_number || 'Sin registrar' }}</p></section></aside></div>
  } @else { <div class="card"><h1>Agente</h1><p>{{ error() || 'Cargando…' }}</p></div> }</main>`,
  styleUrl: './agent-detail-page.component.scss',
})
export class AgentDetailPageComponent {
  private readonly api = inject(AgentsApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly propertiesApi = inject(PropertiesApiService);
  private readonly contactsApi = inject(ContactsApiService);
  private readonly closingsApi = inject(ClosingsApiService);
  readonly agent = signal<AgentProfile | null>(null);
  readonly error = signal('');
  readonly properties = signal<PropertyDto[]>([]); readonly contacts = signal<ContactDto[]>([]); readonly closings = signal<ClosingDto[]>([]);
  readonly loadingWork = signal(true); readonly workError = signal('');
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
