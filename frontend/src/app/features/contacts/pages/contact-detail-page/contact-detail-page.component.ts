import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ContactDto, ContactsApiService, FollowUpDto } from '../../data-access/contacts-api.service';
import { AuthService } from '../../../../core/auth/auth.service';

@Component({ selector: 'app-contact-detail-page', imports: [DisplayLabelPipe, RouterLink, DatePipe, FormsModule], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './contact-detail-page.component.html', styleUrl: './contact-detail-page.component.scss' })
export class ContactDetailPageComponent {
  private readonly api = inject(ContactsApiService); private readonly route = inject(ActivatedRoute);
  readonly auth = inject(AuthService);
  readonly contact = signal<ContactDto | null>(null); readonly error = signal('');
  readonly saving = signal(false);
  activityType = 'nota'; activityContent = ''; followUpAt = ''; followUpNote = '';
  readonly editingFollowUp = signal(''); editDueAt = ''; editNote = '';
  constructor() { const id = this.route.snapshot.paramMap.get('id'); if (id) this.api.get(id).subscribe({ next: (item) => this.contact.set(item), error: () => this.error.set('No se encontró el contacto.') }); }
  addActivity(): void {
    const contact = this.contact();
    if (!contact || !this.activityContent.trim() || this.saving()) return;
    this.saving.set(true); this.error.set('');
    this.api.addActivity(contact.id, { type: this.activityType, content: this.activityContent.trim(), occurred_at: new Date().toISOString() }).subscribe({
      next: activity => { this.contact.update(item => item ? { ...item, activities: [activity, ...item.activities] } : item); this.activityContent = ''; this.saving.set(false); },
      error: () => { this.error.set('No se pudo registrar la actividad.'); this.saving.set(false); },
    });
  }
  addFollowUp(): void {
    const contact = this.contact(); const date = new Date(this.followUpAt);
    if (!contact || !this.followUpAt || !Number.isFinite(date.getTime()) || this.saving()) return;
    this.saving.set(true); this.error.set('');
    this.api.addFollowUp(contact.id, { due_at: date.toISOString(), note: this.followUpNote.trim() }).subscribe({
      next: followUp => { this.contact.update(item => item ? { ...item, follow_ups: [...item.follow_ups, followUp] } : item); this.followUpAt = ''; this.followUpNote = ''; this.saving.set(false); },
      error: () => { this.error.set('No se pudo programar el seguimiento.'); this.saving.set(false); },
    });
  }
  editFollowUp(item: FollowUpDto): void {
    const date = new Date(item.due_at);
    this.editDueAt = new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    this.editNote = item.note; this.editingFollowUp.set(item.id);
  }
  saveFollowUp(id: string): void {
    const contact = this.contact(); const date = new Date(this.editDueAt);
    if (!contact || !this.editDueAt || !Number.isFinite(date.getTime()) || this.saving()) return;
    this.saving.set(true); this.error.set('');
    this.api.updateFollowUp(contact.id, id, { due_at: date.toISOString(), note: this.editNote.trim() }).subscribe({
      next: updated => { this.contact.update(item => item ? { ...item, follow_ups: item.follow_ups.map(followUp => followUp.id === id ? updated : followUp) } : item); this.editingFollowUp.set(''); this.saving.set(false); },
      error: () => { this.error.set('No se pudo actualizar el seguimiento.'); this.saving.set(false); },
    });
  }
  completeFollowUp(id: string): void {
    const contact = this.contact();
    if (!contact) return;
    this.error.set('');
    this.api.completeFollowUp(contact.id, id).subscribe({
      next: () => this.api.get(contact.id).subscribe({ next: (item) => this.contact.set(item), error: () => this.error.set('No se pudo actualizar el contacto.') }),
      error: () => this.error.set('No se pudo completar el seguimiento.'),
    });
  }
}
