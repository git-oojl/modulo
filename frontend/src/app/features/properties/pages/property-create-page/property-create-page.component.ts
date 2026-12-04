import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { PropertiesApiService } from '../../data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { UserReference } from '../../../../core/api/api.models';
@Component({
  selector: 'app-property-create-page',
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './property-create-page.component.html',
  styleUrl: './property-create-page.component.scss',
})
export class PropertyCreatePageComponent {
  private readonly api = inject(PropertiesApiService);
  private readonly router = inject(Router);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  readonly agents = signal<UserReference[]>([]);
  readonly error = signal('');
  form = {
    title: '', type: 'casa' as const, operation: 'venta' as const,
    status: 'borrador' as const, price: '', currency: 'MXN', city: 'Tijuana',
    neighborhood: '', address: '', public_location: '', description: '',
    is_public: false, advisor_id: '',
    bedrooms: null as number | null, bathrooms: null as number | null, parking_spaces: null as number | null,
    area_m2: null as number | null, land_area_m2: null as number | null,
  };

  constructor() {
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los asesores.') });
  }

  save(): void {
    this.error.set('');
    this.api.create({ ...this.form, area_m2: this.form.area_m2 == null ? null : String(this.form.area_m2), land_area_m2: this.form.land_area_m2 == null ? null : String(this.form.land_area_m2), advisor_id: this.form.advisor_id || undefined }).subscribe({
      next: (property) => void this.router.navigate(['/app/propiedades', property.id]),
      error: () => this.error.set('No se pudo guardar la propiedad. Revisa los datos.'),
    });
  }
}
