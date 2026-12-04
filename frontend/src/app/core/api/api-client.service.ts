import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { EMPTY, Observable, expand, scan } from 'rxjs';
import { PaginatedResponse } from './api.models';

/** Single future entry point for typed calls to the versioned Django API. */
@Injectable({ providedIn: 'root' })
export class ApiClientService {
  protected readonly http = inject(HttpClient);
  protected readonly apiRoot = '/api/v1';

  protected getAllPages<T>(url: string, params = new HttpParams()): Observable<PaginatedResponse<T>> {
    return this.http.get<PaginatedResponse<T>>(url, { params }).pipe(
      expand((page) => {
        if (!page.next) return EMPTY;
        const pageNumber = new URL(page.next, window.location.origin).searchParams.get('page');
        if (!pageNumber) throw new Error('La respuesta paginada no contiene una página siguiente válida.');
        return this.http.get<PaginatedResponse<T>>(url, { params: params.set('page', pageNumber) });
      }),
      scan((accumulated, page) => ({ ...page, results: [...accumulated.results, ...page.results] }),
        { count: 0, next: null, previous: null, results: [] } as PaginatedResponse<T>),
    );
  }
}
