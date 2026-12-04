import { ChangeDetectionStrategy, ChangeDetectorRef, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { PropertiesApiService } from '../../data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { UserReference } from '../../../../core/api/api.models';
@Component({
  selector: 'app-property-edit-page',
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './property-edit-page.component.html',
  styleUrl: './property-edit-page.component.scss',
})
export class PropertyEditPageComponent {
  private readonly api = inject(PropertiesApiService);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  readonly error = signal('');
  readonly agents = signal<UserReference[]>([]);
  readonly id = this.route.snapshot.paramMap.get('id') ?? '';
  form: any = null;
  constructor() {
    if (this.id) this.api.get(this.id).subscribe({ next: (property) => { this.form = { ...property, advisor_id: property.advisor?.id ?? null, price: String(Number(property.price)) }; this.changeDetector.markForCheck(); }, error: () => this.error.set('No se pudo cargar la propiedad.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los agentes.') });
  }
  currentAgentIsInactive(): boolean { return !!this.form?.advisor && !this.agents().some(agent => agent.id === this.form.advisor.id); }
  save(): void { if (this.form) this.api.update(this.id, { ...this.form, is_public: this.form.status === 'activa' && this.form.is_public }).subscribe({ next: () => void this.router.navigate(['/app/propiedades', this.id]), error: () => this.error.set('No se pudo guardar los cambios.') }); }
}
