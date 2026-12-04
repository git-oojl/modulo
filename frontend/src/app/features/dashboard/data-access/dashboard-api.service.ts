import { Injectable } from '@angular/core';
import { HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiClientService } from '../../../core/api/api-client.service';

export interface MoneySummary { currency: string; count: number; sales: string | null; rentals: string | null; pending_commission: string | null; reported_commission: string | null; confirmed_commission: string | null; agent_share: string; business_share: string; unsplit_commissions: number; uncalculated_commissions: number; }
export interface FinanceBucket { start: string; end: string; values: Record<string, { sales: string; rentals: string; commission: string }>; }
export type FinancePeriod = 'week' | 'month' | 'quarter' | 'year' | 'all' | 'custom';
export interface HotProperty { id: string; title: string; city: string; price: string; currency: string; interests: number; appointments: number; image: string | null; }
export interface DashboardDto { hot_properties: HotProperty[]; upcoming_appointments: { id: string; starts_at: string; contact: string; property: string | null; status: string }[]; recent_appointments: { id: string; starts_at: string; contact: string; property: string | null; status: string }[]; pending_follow_up_count: number; pending_follow_ups: { id: string; contact_id: string; due_at: string; contact: string; assigned_to: string; note: string }[]; properties_by_status: { status: string; count: number }[]; appointment_trends: { date: string; count: number; previous_count: number }[]; sales_count: number; sales_goal: { target: number | null; count: number; scope: 'equipo' | 'personal' }; monthly_sales: { month: string; amount: string }[]; finance_period: { from: string; to: string; granularity: 'day' | 'week' | 'month' | 'year' }; finance_series: FinanceBucket[]; recent_activity: { id: string; contact_id: string; contact: string; type: string; content: string; occurred_at: string }[]; money_by_currency: MoneySummary[]; closings: { count: number }; }
@Injectable({ providedIn: 'root' })
export class DashboardApiService extends ApiClientService {
  get(period: FinancePeriod = 'year', from?: string, to?: string): Observable<DashboardDto> {
    let params = new HttpParams().set('period', period);
    if (period === 'custom' && from && to) params = params.set('from', from).set('to', to);
    return this.http.get<DashboardDto>(`${this.apiRoot}/dashboard/`, { params });
  }
}
