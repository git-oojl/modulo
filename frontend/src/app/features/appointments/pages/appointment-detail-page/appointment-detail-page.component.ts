import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AppointmentDto, AppointmentsApiService } from '../../data-access/appointments-api.service';

@Component({
  selector: 'app-appointment-detail-page',
  imports: [DisplayLabelPipe, RouterLink, DatePipe],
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
}
