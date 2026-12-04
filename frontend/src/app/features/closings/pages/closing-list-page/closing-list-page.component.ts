import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { formatMoney, formatNumber } from '../../../../shared/formatting/format-number';
import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';
import { Router, RouterLink } from '@angular/router';
import { ClosingDto, ClosingsApiService } from '../../data-access/closings-api.service';
import { AuthService } from '../../../../core/auth/auth.service';

@Component({
  selector: 'app-closing-list-page',
  standalone: true,
  imports: [DisplayLabelPipe, CommonModule, FormsModule, MatIconModule, RouterLink],
  templateUrl: './closing-list-page.component.html',
  styleUrl: './closing-list-page.component.scss',
})
export class ClosingListPageComponent {
  private readonly api = inject(ClosingsApiService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly router = inject(Router);
  readonly auth = inject(AuthService);
  readonly page = {
    eyebrow: 'Operaciones',
    title: 'Cierres',
    description: 'Ventas y rentas concretadas, con filtros y comisión estimada.',
  };

  busqueda = '';
  selectedOperation = 'todas'; selectedStatus = 'todos'; selectedCommissionStatus = 'todos';
  showTrash = false;
  currentPage = 1;
  cierres: ReturnType<ClosingListPageComponent['toRow']>[] = [];
  loading = false; loadError = '';
  constructor() { this.load(); }
  load(): void {
    this.loading = true; this.loadError = '';
    this.api.list(this.showTrash ? { trash: '1' } : {}).subscribe({ next: ({ results }) => { this.cierres = results.map((item) => this.toRow(item)); this.changeDetector.markForCheck(); }, complete: () => { this.loading = false; this.currentPage = Math.min(this.currentPage, this.totalPages); this.changeDetector.markForCheck(); }, error: () => { this.loading = false; this.loadError = 'No se pudieron cargar los cierres.'; this.changeDetector.markForCheck(); } });
  }

  limpiarFiltros() {
    this.busqueda = '';
    this.selectedOperation = 'todas'; this.selectedStatus = 'todos'; this.selectedCommissionStatus = 'todos';
  }

  getStatusClass(status: string): string {
    return status === 'vigente' ? 'badge-success' : 'badge-danger';
  }

  getComisionStatusClass(estado: string): string {
    return estado === 'reportada_pagada' ? 'badge-success' : 'badge-warning';
  }

  abrirModalNuevo() {
    void this.router.navigate(['/app/cierres/nuevo']);
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  abrirModalEditar(cierre: any) {
    void this.router.navigate(['/app/cierres', cierre.id, 'editar']);
  }

  eliminarCierre(id: string) {
    if (!confirm('¿Anular este cierre? La propiedad no se reactivará automáticamente.')) return;
    this.api.void(id).subscribe({ next: () => this.load(), error: () => { this.loadError = 'No se pudo anular el cierre.'; this.changeDetector.markForCheck(); } });
  }
  toggleTrash(): void { this.showTrash = !this.showTrash; this.currentPage = 1; this.limpiarFiltros(); this.cierres = []; this.load(); }
  trashClosing(id: string): void { if (confirm('¿Enviar este cierre anulado a la papelera?')) this.api.trash(id).subscribe({ next: () => this.load(), error: () => { this.loadError = 'No se pudo enviar a la papelera.'; this.changeDetector.markForCheck(); } }); }
  restoreClosing(id: string): void { this.api.restore(id).subscribe({ next: () => this.load(), error: () => { this.loadError = 'No se pudo restaurar el cierre.'; this.changeDetector.markForCheck(); } }); }
  get totalPages(): number { return Math.max(1, Math.ceil(this.filteredCierres.length / 5)); }
  get pagedCierres() { const page = Math.min(this.currentPage, this.totalPages); return this.filteredCierres.slice((page - 1) * 5, page * 5); }

  get filteredCierres() {
    const query = this.busqueda.trim().toLowerCase();
    return this.cierres.filter((item) => (!query || [item.propiedad, item.contacto, item.asesor].join(' ').toLowerCase().includes(query)) && (this.selectedOperation === 'todas' || item.operation === this.selectedOperation) && (this.selectedStatus === 'todos' || item.status === this.selectedStatus) && (this.selectedCommissionStatus === 'todos' || item.estadoComision === this.selectedCommissionStatus));
  }

  private toRow(item: ClosingDto) {
    const commission = formatMoney(item.commission?.amount, item.currency);
    const percentage = item.commission?.percentage ? ' (' + formatNumber(item.commission.percentage) + '%)' : '';
    return { id: item.id, fecha: new Date(item.closed_on).toLocaleDateString('es-MX'), propiedad: item.property_detail?.title ?? item.property, contacto: item.contact_detail?.name ?? item.contact, asesor: item.advisor.display_name, operation: item.operation, tipoOperacion: item.operation === 'venta' ? 'Venta' : 'Renta', monto: formatMoney(item.amount, item.currency), comision: commission + percentage, status: item.status, estadoComision: item.commission?.status ?? 'pendiente' };
  }
}
