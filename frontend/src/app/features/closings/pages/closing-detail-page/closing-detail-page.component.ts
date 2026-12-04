import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { formatMoney } from '../../../../shared/formatting/format-number';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ClosingDto, ClosingsApiService } from '../../data-access/closings-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { DatePipe } from '@angular/common';
import { CommissionDto } from '../../data-access/closings-api.service';

@Component({ selector: 'app-closing-detail-page', imports: [DisplayLabelPipe, RouterLink, DatePipe], changeDetection: ChangeDetectionStrategy.OnPush, templateUrl: './closing-detail-page.component.html', styleUrl: './closing-detail-page.component.scss' })
export class ClosingDetailPageComponent {
  readonly formatMoney = formatMoney;
  private readonly api = inject(ClosingsApiService); private readonly route = inject(ActivatedRoute);
  readonly auth = inject(AuthService);
  readonly closing = signal<ClosingDto | null>(null); readonly error = signal('');
  readonly paymentBusy = signal(false);
  constructor() { const id = this.route.snapshot.paramMap.get('id'); if (id) this.api.get(id).subscribe({ next: (item) => this.closing.set(item), error: () => this.error.set('No se encontró el cierre.') }); }
  voidClosing(): void { const item = this.closing(); if (item && confirm(item.commission.payment_confirmed_at ? 'Este cierre tiene una comisión recibida confirmada. ¿Anularlo? La propiedad no se reactivará automáticamente.' : '¿Anular este cierre? La propiedad no se reactivará automáticamente.')) this.api.void(item.id).subscribe({ next: (updated) => this.closing.set(updated), error: () => this.error.set('No se pudo anular el cierre.') }); }
  proofUrl(id: string): string { return this.api.proofUrl(id); }
  private applyCommission(commission: CommissionDto): void { this.closing.update(item => item ? { ...item, commission } : item); this.paymentBusy.set(false); }
  confirmPayment(value: boolean): void {
    const item = this.closing(); if (!item || this.paymentBusy()) return;
    if (!confirm(value ? '¿Confirmar que se recibió la comisión de este cierre?' : '¿Retirar la confirmación de recepción de esta comisión?')) return;
    this.paymentBusy.set(true); this.error.set('');
    this.api.confirmPayment(item.id, value).subscribe({ next: data => this.applyCommission(data), error: response => { this.error.set(response.error?.detail || 'No se pudo actualizar la confirmación.'); this.paymentBusy.set(false); } });
  }
  uploadProof(event: Event): void {
    const input = event.target as HTMLInputElement; const file = input.files?.[0]; const item = this.closing();
    if (!file || !item || this.paymentBusy()) return;
    this.paymentBusy.set(true); this.error.set('');
    this.api.uploadPaymentProof(item.id, file).subscribe({ next: data => { this.applyCommission(data); input.value = ''; }, error: response => { this.error.set(response.error?.detail || 'No se pudo subir el comprobante.'); this.paymentBusy.set(false); input.value = ''; } });
  }
  removeProof(): void {
    const item = this.closing(); if (!item || this.paymentBusy() || !confirm('¿Quitar el comprobante de pago?')) return;
    this.paymentBusy.set(true); this.error.set('');
    this.api.removePaymentProof(item.id).subscribe({ next: data => this.applyCommission(data), error: response => { this.error.set(response.error?.detail || 'No se pudo quitar el comprobante.'); this.paymentBusy.set(false); } });
  }
}
