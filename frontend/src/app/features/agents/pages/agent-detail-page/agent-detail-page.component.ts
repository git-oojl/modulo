import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AgentProfile, AgentsApiService } from '../../data-access/agents-api.service';

@Component({
  selector: 'app-agent-detail-page',
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<main class="record-page"><a class="back" routerLink="/app/asesores">← Volver a asesores</a>@if (agent(); as item) { <header class="header"><div><h1>{{ item.display_name }}</h1><div class="tags"><span class="tag">Asesor</span></div></div></header><div class="layout"><div class="stack"><section class="card"><h2 class="label">Correo</h2><p class="value">{{ item.email || 'Sin correo' }}</p></section><section class="card"><h2 class="label">Teléfono</h2><p class="value">{{ item.phone || 'Sin teléfono' }}</p></section></div><aside class="stack"><section class="card"><h2 class="label">Cédula o licencia</h2><p class="value">{{ item.license_number || 'Sin registrar' }}</p></section></aside></div> } @else { <div class="card"><h1>Asesor</h1><p>{{ error() || 'Cargando…' }}</p></div> }</main>`,
  styleUrl: './agent-detail-page.component.scss',
})
export class AgentDetailPageComponent {
  private readonly api = inject(AgentsApiService);
  private readonly route = inject(ActivatedRoute);
  readonly agent = signal<AgentProfile | null>(null);
  readonly error = signal('');
  constructor() { const id = this.route.snapshot.paramMap.get('id'); if (id) this.api.get(id).subscribe({ next: item => this.agent.set(item), error: () => this.error.set('No se pudo cargar el asesor.') }); }
}
