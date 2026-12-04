import { ChangeDetectionStrategy, ChangeDetectorRef, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AppointmentsApiService } from '../../data-access/appointments-api.service';

@Component({ selector: 'app-appointment-edit-page', imports: [FormsModule, RouterLink], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './appointment-edit-page.component.html', styleUrl: './appointment-edit-page.component.scss' })
export class AppointmentEditPageComponent {
  private readonly api = inject(AppointmentsApiService); private readonly route = inject(ActivatedRoute); private readonly router = inject(Router);
  private readonly changeDetector = inject(ChangeDetectorRef);
  readonly id = this.route.snapshot.paramMap.get('id') ?? ''; readonly error = signal(''); form: any = null;
  private localDate(value: string): string { const date = new Date(value); return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16); }
  constructor() { if (this.id) this.api.get(this.id).subscribe({ next: (item) => { this.form = { ...item, starts_at: this.localDate(item.starts_at), ends_at: item.ends_at ? this.localDate(item.ends_at) : '' }; this.changeDetector.markForCheck(); }, error: () => this.error.set('No se pudo cargar la cita.') }); }
  save(): void { if (!this.form) return; const start = new Date(this.form.starts_at); const end = this.form.ends_at ? new Date(this.form.ends_at) : null; if (!Number.isFinite(start.getTime()) || (end && (!Number.isFinite(end.getTime()) || end <= start))) { this.error.set('Revisa la fecha y la hora de término.'); return; } const payload = { purpose: this.form.purpose, starts_at: start.toISOString(), ends_at: end?.toISOString() || null, notes: this.form.notes, status: this.form.status }; this.api.update(this.id, payload).subscribe({ next: () => void this.router.navigate(['/app/citas', this.id]), error: () => this.error.set('No se pudo guardar los cambios.') }); }
}
