import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { AuthService } from '../../../../core/auth/auth.service';
import { DashboardApiService, DashboardDto, FinanceBucket, FinancePeriod } from '../../data-access/dashboard-api.service';

@Component({
  selector: 'app-dashboard-page',
  standalone: true,
  imports: [CommonModule, RouterLink, FormsModule],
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
  readonly period = signal<FinancePeriod>('year');
  readonly showCustom = signal(false);
  readonly financeLoading = signal(false);
  readonly currency = signal('MXN');
  readonly metric = signal<'sales' | 'rentals' | 'commission'>('sales');
  readonly periods: { key: FinancePeriod; label: string }[] = [
    { key: 'week', label: '7 días' }, { key: 'month', label: '30 días' },
    { key: 'quarter', label: '90 días' }, { key: 'year', label: '1 año' }, { key: 'all', label: 'Todo' },
  ];
  customFrom = ''; customTo = '';
  private request?: Subscription;

  get nombreUsuario(): string {
    return this.auth.user()?.displayName ?? 'Usuario';
  }

  fechaActual = new Date();

  constructor() { this.load(); }
  load(period: FinancePeriod = this.period()): void {
    if (period === 'custom' && (!this.customFrom || !this.customTo || this.customFrom > this.customTo)) {
      this.error.set('Selecciona un rango de fechas válido.'); return;
    }
    this.request?.unsubscribe();
    this.error.set('');
    if (!this.dashboard()) this.loading.set(true);
    this.financeLoading.set(true);
    this.request = this.dashboardApi.get(period, this.customFrom, this.customTo).subscribe({ next: (data) => {
      this.dashboard.set(data);
      this.period.set(period);
      if (!data.money_by_currency.some(item => item.currency === this.currency())) this.currency.set(data.money_by_currency[0]?.currency ?? 'MXN');
      this.loading.set(false);
      this.financeLoading.set(false);
    }, error: (response) => { this.loading.set(false); this.financeLoading.set(false); this.error.set(response.error?.period?.[0] || 'No se pudo cargar el resumen. Comprueba tu conexión.'); } });
  }
  propertyCount(status: string): number { return this.dashboard()?.properties_by_status.find((item) => item.status === status)?.count ?? 0; }
  get totalProperties(): number { return this.dashboard()?.properties_by_status.reduce((total, item) => total + item.count, 0) ?? 0; }
  get activePercentage(): number { return this.totalProperties ? Math.round(100 * this.propertyCount('activa') / this.totalProperties) : 0; }
  get salesGoalPercentage(): number { const goal = this.dashboard()?.sales_goal; return goal?.target ? Math.round(goal.count / goal.target * 100) : 0; }
  get selectedMoney() { return this.dashboard()?.money_by_currency.find(item => item.currency === this.currency()); }
  bucketValue(bucket: FinanceBucket): number { return Number(bucket.values[this.currency()]?.[this.metric()] ?? 0); }
  get chartMaximum(): number { return Math.max(1, ...(this.dashboard()?.finance_series ?? []).map(bucket => this.bucketValue(bucket))); }
  get splitPercent(): number { const data = this.selectedMoney; const agent = Number(data?.agent_share ?? 0); const business = Number(data?.business_share ?? 0); return agent + business ? 100 * agent / (agent + business) : 0; }
  get splitTotal(): number { return Number(this.selectedMoney?.agent_share ?? 0) + Number(this.selectedMoney?.business_share ?? 0); }
  bucketLabel(bucket: FinanceBucket): string { const date = new Date(bucket.start + 'T12:00:00'); const granularity = this.dashboard()?.finance_period.granularity; return date.toLocaleDateString('es-MX', granularity === 'year' ? { year: 'numeric' } : granularity === 'month' ? { month: 'short', year: '2-digit' } : { day: 'numeric', month: 'short' }); }
  money(value: string | number): string { return '$' + new Intl.NumberFormat('es-MX', { maximumFractionDigits: 0 }).format(Number(value)); }
  compactMoney(value: number): string { return '$' + new Intl.NumberFormat('es-MX', { notation: 'compact', maximumFractionDigits: 1 }).format(value); }
}
