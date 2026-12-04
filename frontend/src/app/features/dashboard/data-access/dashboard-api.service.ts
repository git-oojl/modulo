import { Injectable } from '@angular/core';
import { HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiClientService } from '../../../core/api/api-client.service';

export interface DashboardDto { upcoming_appointments: { id: string; starts_at: string; contact: string; property: string | null; status: string }[]; recent_appointments: { id: string; starts_at: string; contact: string; property: string | null; status: string }[]; pending_follow_up_count: number; pending_follow_ups: { id: string; contact_id: string; due_at: string; contact: string; assigned_to: string; note: string }[]; properties_by_status: { status: string; count: number }[]; appointment_trends: { date: string; count: number; previous_count: number }[]; sales_count: number; sales_goal: { target: number | null; count: number; scope: 'equipo' | 'personal' }; monthly_sales: { month: string; amount: string }[]; recent_activity: { id: string; contact_id: string; contact: string; type: string; content: string; occurred_at: string }[]; money_by_currency: { currency: string; count: number; sales: string | null; rentals: string | null; pending_commission: string | null; reported_commission: string | null; confirmed_commission: string | null; agent_share: string; business_share: string; unsplit_commissions: number; uncalculated_commissions: number }[]; closings: { count: number }; }
@Injectable({ providedIn: 'root' })
export class DashboardApiService extends ApiClientService {
  get(days = 14): Observable<DashboardDto> { return this.http.get<DashboardDto>(`${this.apiRoot}/dashboard/`, { params: new HttpParams().set('days', days) }); }
}
