import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AppointmentDto, AppointmentsApiService } from '../../data-access/appointments-api.service';

@Component({
  selector: 'app-appointment-detail-page',
  imports: [DisplayLabelPipe, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './appointment-detail-page.component.html',
  styleUrl: './appointment-detail-page.component.scss',
})
export class AppointmentDetailPageComponent {
  private readonly api = inject(AppointmentsApiService);
  private readonly route = inject(ActivatedRoute);
  readonly appointment = signal<AppointmentDto | null>(null);
  readonly error = signal('');
  readonly completion = signal('');
  readonly completing = signal(false);
  readonly followUpAt = signal('');
  readonly followUpNote = signal('');
  readonly imageFailed = signal(false);
  dateLabel(value: string): string { return new Date(value).toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }); }
  timeLabel(value: string): string { return new Date(value).toLocaleTimeString('es-MX', { hour: 'numeric', minute: '2-digit' }); }
  sameDay(first: string, second: string): boolean { return new Date(first).toDateString() === new Date(second).toDateString(); }
  readonly editingResult = signal(false);
  readonly correctedResult = signal('');
  get coverImage() {
    const media = this.appointment()?.property_detail?.media ?? [];
    const images = media.filter((item) => !/\.pdf(?:[?#]|$)/i.test(item.file));
    return images.find((item) => item.is_cover) ?? images[0] ?? null;
  }

  constructor() {
    const id = this.route.snapshot.paramMap.get('id');
    if (id) this.api.get(id).subscribe({ next: (appointment) => this.appointment.set(appointment), error: () => this.error.set('No se encontró la cita.') });
  }

  complete(): void {
    const appointment = this.appointment();
    if (!appointment || !this.completion().trim()) return;
    this.completing.set(true);
    this.api.complete(appointment.id, { result: this.completion(), next_follow_up_at: this.followUpAt() ? new Date(this.followUpAt()).toISOString() : null, follow_up_note: this.followUpNote() }).subscribe({
      next: (updated) => { this.appointment.set(updated); this.completing.set(false); },
      error: () => { this.error.set('No se pudo completar la cita.'); this.completing.set(false); },
    });
  }
  correctResult(): void {
    const appointment = this.appointment(); const result = this.correctedResult().trim();
    if (!appointment || !result || this.completing()) return;
    this.completing.set(true); this.error.set('');
    this.api.correctResult(appointment.id, result).subscribe({ next: updated => { this.appointment.set(updated); this.editingResult.set(false); this.completing.set(false); }, error: () => { this.error.set('No se pudo corregir el resultado.'); this.completing.set(false); } });
  }
}
