import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';
import { Router, RouterLink } from '@angular/router';
import { AppointmentsApiService, AppointmentDto } from '../../data-access/appointments-api.service';

@Component({
  selector: 'app-appointments-page',
  standalone: true,
  imports: [DisplayLabelPipe, CommonModule, FormsModule, MatIconModule, RouterLink],
  templateUrl: './appointments-page.component.html',
  styleUrl: './appointments-page.component.scss',
})
export class AppointmentsPageComponent {
  private readonly api = inject(AppointmentsApiService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly router = inject(Router);
  busqueda = '';
  selectedStatus = 'todos'; selectedPurpose = 'todos'; selectedAgent = 'todos';
  currentPage = 1;
  citas: ReturnType<AppointmentsPageComponent['toRow']>[] = [];
  loading = false; loadError = '';
  constructor() { this.load(); }
  load(): void {
    this.loading = true; this.loadError = '';
    this.api.list().subscribe({ next: ({ results }) => { this.citas = results.map((item) => this.toRow(item)); this.changeDetector.markForCheck(); }, complete: () => { this.loading = false; this.currentPage = Math.min(this.currentPage, this.totalPages); this.changeDetector.markForCheck(); }, error: () => { this.loading = false; this.loadError = 'No se pudieron cargar las citas.'; this.changeDetector.markForCheck(); } });
  }

  limpiarFiltros() {
    this.busqueda = '';
    this.currentPage = 1;
    this.selectedStatus = 'todos'; this.selectedPurpose = 'todos'; this.selectedAgent = 'todos';
  }

  get availableAgents(): { id: string; name: string }[] {
    return [...new Map(this.citas.map((item) => [item.advisorId, { id: item.advisorId, name: item.agente }])).values()];
  }

  getCitaStatusClass(status: string): string {
    switch (status.toLowerCase()) {
      case 'confirmada': return 'badge-success';
      case 'programada': return 'badge-info';
      case 'completada': return 'badge-completed';
      default: return 'badge-default';
    }
  }

  abrirModalNuevo() {
    void this.router.navigate(['/app/citas/nueva']);
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  abrirModalEditar(cita: any) {
    void this.router.navigate(['/app/citas', cita.id, 'editar']);
  }

  get filteredCitas() {
    const query = this.busqueda.trim().toLowerCase();
    return this.citas.filter((item) => (!query || [item.contacto, item.propiedad, item.agente].join(' ').toLowerCase().includes(query)) && (this.selectedStatus === 'todos' || item.status === this.selectedStatus) && (this.selectedPurpose === 'todos' || item.proposito === this.selectedPurpose) && (this.selectedAgent === 'todos' || item.advisorId === this.selectedAgent));
  }
  get totalPages(): number { return Math.max(1, Math.ceil(this.filteredCitas.length / 5)); }
  get pagedCitas() { const page = Math.min(this.currentPage, this.totalPages); return this.filteredCitas.slice((page - 1) * 5, page * 5); }

  eliminarCita(id: string) {
    if (!confirm('¿Cancelar esta cita?')) return;
    this.api.cancel(id).subscribe({ next: () => this.load(), error: () => { this.loadError = 'No se pudo cancelar la cita.'; this.changeDetector.markForCheck(); } });
  }

  private toRow(item: AppointmentDto) {
    const date = new Date(item.starts_at);
    return { id: item.id, fecha: item.starts_at.slice(0, 16), fechaDisplay: date.toLocaleDateString('es-MX', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }).replace(/^./, letter => letter.toUpperCase()), horaDisplay: date.toLocaleTimeString('es-MX', { hour: 'numeric', minute: '2-digit' }), ubicacion: item.property_detail?.public_location || [item.property_detail?.neighborhood, item.property_detail?.city].filter(Boolean).join(', ') || item.property_detail?.title || 'Sin propiedad', contacto: item.contact_detail?.name ?? item.contact, propiedad: item.property_detail?.title ?? '', proposito: item.purpose, status: item.status, agente: item.advisor.display_name, advisorId: item.advisor.id };
  }
}
