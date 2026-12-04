import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { ApiClientService } from '../../../core/api/api-client.service';
import { PaginatedResponse, UserReference } from '../../../core/api/api.models';

@Injectable({ providedIn: 'root' })
export class AgentsApiService extends ApiClientService {
  list(): Observable<PaginatedResponse<UserReference>> { return this.getAllPages<UserReference>(`${this.apiRoot}/agents/`); }
  get(id: string): Observable<AgentProfile> { return this.http.get<AgentProfile>(`${this.apiRoot}/agents/${id}/`); }
}
export interface AgentProfile extends UserReference { username: string; email: string; phone: string; license_number: string; }
