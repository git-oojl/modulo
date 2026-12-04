import { ChangeDetectionStrategy, ChangeDetectorRef, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ClosingsApiService } from '../../data-access/closings-api.service';

@Component({ selector: 'app-closing-edit-page', imports: [FormsModule, RouterLink], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './closing-edit-page.component.html', styleUrl: './closing-edit-page.component.scss' })
export class ClosingEditPageComponent {
  private readonly api = inject(ClosingsApiService); private readonly route = inject(ActivatedRoute); private readonly router = inject(Router);
  private readonly changeDetector = inject(ChangeDetectorRef);
  readonly id = this.route.snapshot.paramMap.get('id') ?? ''; readonly error = signal(''); readonly saving = signal(false); form: any = null;
  constructor() { if (this.id) this.api.get(this.id).subscribe({ next: (item) => { this.form = { ...item, amount: String(Number(item.amount)), commission_percentage: item.commission?.percentage == null ? '' : String(Number(item.commission.percentage)), agent_share_percentage: item.commission?.agent_share_percentage == null ? '' : String(Number(item.commission.agent_share_percentage)) }; this.changeDetector.markForCheck(); }, error: () => this.error.set('No se pudo cargar el cierre.') }); }
  save(): void { if (!this.form || this.saving()) return; this.error.set(''); this.saving.set(true); this.api.update(this.id, { closed_on: this.form.closed_on, amount: this.form.amount, currency: this.form.currency, notes: this.form.notes, commission: { percentage: this.form.commission_percentage === '' ? null : this.form.commission_percentage, agent_share_percentage: this.form.agent_share_percentage === '' ? null : this.form.agent_share_percentage, status: this.form.commission.status } }).subscribe({ next: () => void this.router.navigate(['/app/cierres', this.id]), error: (response) => { this.saving.set(false); this.error.set(response.error?.detail || 'No se pudo guardar el cierre. Revisa los datos y el porcentaje de comisión.'); } }); }
}
