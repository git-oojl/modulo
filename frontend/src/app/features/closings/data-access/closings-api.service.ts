import { HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiClientService } from '../../../core/api/api-client.service';
import { PaginatedResponse, UserReference } from '../../../core/api/api.models';

export interface CommissionDto { id: string; percentage: string | null; amount: string | null; status: 'pendiente' | 'reportada_pagada'; agent_share_percentage: string | null; agent_amount: string | null; business_amount: string | null; payment_confirmed_at: string | null; payment_confirmed_by: UserReference | null; proof_available: boolean; }
export interface ClosingDto {
  id: string; property: string; contact: string; advisor: UserReference; operation: 'venta' | 'renta'; closed_on: string;
  amount: string; currency: string; status: 'vigente' | 'anulado'; notes: string; voided_at: string | null;
  commission: CommissionDto; property_detail?: { title: string }; contact_detail?: { name: string };
}
export interface ClosingPayload { property: string; contact: string; operation: 'venta' | 'renta'; closed_on: string; amount: string; currency?: string; notes?: string; advisor_id?: string; commission?: { percentage?: string | null; agent_share_percentage?: string | null; status?: CommissionDto['status'] }; }

@Injectable({ providedIn: 'root' })
export class ClosingsApiService extends ApiClientService {
  readonly resource = `${this.apiRoot}/closings`;

  list(filters: Record<string, string | undefined> = {}): Observable<PaginatedResponse<ClosingDto>> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(filters)) if (value?.trim()) params = params.set(key, value.trim());
    return this.getAllPages<ClosingDto>(`${this.resource}/`, params);
  }
  get(id: string): Observable<ClosingDto> { return this.http.get<ClosingDto>(`${this.resource}/${id}/`); }
  create(payload: ClosingPayload): Observable<ClosingDto> { return this.http.post<ClosingDto>(`${this.resource}/`, payload); }
  update(id: string, payload: Partial<ClosingPayload>): Observable<ClosingDto> { return this.http.patch<ClosingDto>(`${this.resource}/${id}/`, payload); }
  void(id: string): Observable<ClosingDto> { return this.http.post<ClosingDto>(`${this.resource}/${id}/void/`, {}); }
  trash(id: string): Observable<void> { return this.http.delete<void>(`${this.resource}/${id}/`); }
  restore(id: string): Observable<ClosingDto> { return this.http.post<ClosingDto>(`${this.resource}/${id}/restore/`, {}); }
  updateCommission(id: string, payload: { percentage?: string | null; status?: CommissionDto['status'] }): Observable<CommissionDto> { return this.http.patch<CommissionDto>(`${this.resource}/${id}/commission/`, payload); }
  confirmPayment(id: string, confirmed: boolean): Observable<CommissionDto> { return this.http.post<CommissionDto>(`${this.resource}/${id}/confirm-payment/`, { confirmed }); }
  uploadPaymentProof(id: string, file: File): Observable<CommissionDto> { const form = new FormData(); form.set('file', file); return this.http.post<CommissionDto>(`${this.resource}/${id}/payment-proof/`, form); }
  removePaymentProof(id: string): Observable<CommissionDto> { return this.http.delete<CommissionDto>(`${this.resource}/${id}/payment-proof/`); }
  proofUrl(id: string): string { return `${this.resource}/${id}/payment-proof/`; }
}
