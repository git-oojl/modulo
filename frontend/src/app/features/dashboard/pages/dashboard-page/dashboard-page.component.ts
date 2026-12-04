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
  readonly appointmentTab = signal<'upcoming' | 'recent'>('upcoming');

  get nombreUsuario(): string {
    return this.auth.user()?.displayName ?? 'Usuario';
  }

  fechaActual = new Date();

  constructor() { this.load(); }
  load(): void {
    this.error.set('');
    this.loading.set(true);
    this.dashboardApi.get().subscribe({ next: (data) => {
      this.dashboard.set(data);
      this.loading.set(false);
    }, error: () => { this.loading.set(false); this.error.set('No se pudo cargar el resumen. Comprueba tu conexión.'); } });
  }
  propertyCount(status: string): number { return this.dashboard()?.properties_by_status.find((item) => item.status === status)?.count ?? 0; }
  get totalProperties(): number { return this.dashboard()?.properties_by_status.reduce((total, item) => total + item.count, 0) ?? 0; }
  get activePercentage(): number { return this.totalProperties ? Math.round(100 * this.propertyCount('activa') / this.totalProperties) : 0; }
  get salesGoalPercentage(): number { const goal = this.dashboard()?.sales_goal; return goal?.target ? Math.round(goal.count / goal.target * 100) : 0; }
  get salesMaximum(): number { return Math.max(1, ...(this.dashboard()?.monthly_sales ?? []).map((month) => Number(month.amount))); }
  monthLabel(month: string): string { return new Date(month + '-15T12:00:00').toLocaleDateString('es-MX', { month: 'short', year: '2-digit' }); }
  money(value: string | number): string { return '$' + new Intl.NumberFormat('es-MX', { maximumFractionDigits: 0 }).format(Number(value)); }
}
