import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../../../core/auth/auth.service';
import { DashboardApiService, DashboardDto } from '../../data-access/dashboard-api.service';

@Component({
  selector: 'app-dashboard-page',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './dashboard-page.component.html',
  styleUrl: './dashboard-page.component.scss',
})
export class DashboardPageComponent {
  private readonly auth = inject(AuthService);
  private readonly dashboardApi = inject(DashboardApiService);
  readonly dashboard = signal<DashboardDto | null>(null);
  readonly error = signal('');
  readonly loading = signal(true);

  get nombreUsuario(): string {
    return this.auth.user()?.displayName ?? 'Usuario';
  }

  fechaActual = new Date();

  proximasCitas: { dia: string; mes: string; nombre: string; propiedad: string; hora: string }[] = [];

  // Solo dejamos 2 para el resumen, o los recortamos en el HTML
  actividadReciente: { icono: string; titulo: string; tipo: string; fecha: string }[] = [];
  constructor() { this.load(); }
  load(): void {
    this.error.set('');
    this.loading.set(true);
    this.dashboardApi.get().subscribe({ next: (data) => {
      this.dashboard.set(data);
      this.proximasCitas = data.upcoming_appointments.map((item) => { const date = new Date(item.starts_at); return { dia: String(date.getDate()), mes: date.toLocaleDateString('es-MX', { month: 'short' }), nombre: item.contact, propiedad: item.property ?? 'Sin propiedad', hora: date.toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit' }) }; });
      this.actividadReciente = data.recent_activity.map((item) => ({ icono: item.type === 'llamada' ? '📞' : '•', titulo: item.content, tipo: item.contact, fecha: new Date(item.occurred_at).toLocaleDateString('es-MX') }));
      this.loading.set(false);
    }, error: () => { this.loading.set(false); this.error.set('No se pudo cargar el resumen. Comprueba tu conexión.'); } });
  }
  propertyCount(status: string): number { return this.dashboard()?.properties_by_status.find((item) => item.status === status)?.count ?? 0; }
  get totalProperties(): number { return this.dashboard()?.properties_by_status.reduce((total, item) => total + item.count, 0) ?? 0; }
  get activePercentage(): number { return this.totalProperties ? Math.round(100 * this.propertyCount('activa') / this.totalProperties) : 0; }
  get chartMaximum(): number { return Math.max(1, ...(this.dashboard()?.appointment_trends ?? []).flatMap((day) => [day.count, day.previous_count])); }
  get salesMaximum(): number { return Math.max(1, ...(this.dashboard()?.monthly_sales ?? []).map((month) => Number(month.amount))); }
  monthLabel(month: string): string { return new Date(month + '-15T12:00:00').toLocaleDateString('es-MX', { month: 'short', year: '2-digit' }); }
  money(value: string | number): string { return '$' + new Intl.NumberFormat('es-MX', { maximumFractionDigits: 0 }).format(Number(value)); }
  chartDate(date: string): string { return new Date(`${date}T12:00:00`).toLocaleDateString('es-MX', { day: 'numeric', weekday: 'short' }).replace('.', ''); }
}
