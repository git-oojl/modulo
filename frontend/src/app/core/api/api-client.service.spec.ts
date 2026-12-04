import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PropertiesApiService } from '../../features/properties/data-access/properties-api.service';

describe('paginated API lists', () => {
  it('publishes the first page immediately and accumulates later pages', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const api = TestBed.inject(PropertiesApiService);
    const http = TestBed.inject(HttpTestingController);
    const snapshots: string[][] = [];

    api.list({ status: 'activa' }).subscribe((page) => snapshots.push(page.results.map((item) => item.id)));
    http.expectOne((request) => request.params.get('status') === 'activa' && !request.params.has('page'))
      .flush({ count: 2, next: 'http://127.0.0.1:8000/api/v1/properties/?status=activa&page=2', previous: null, results: [{ id: 'first' }] });
    http.expectOne((request) => request.params.get('page') === '2' && request.params.get('status') === 'activa')
      .flush({ count: 2, next: null, previous: 'page=1', results: [{ id: 'second' }] });

    expect(snapshots).toEqual([['first'], ['first', 'second']]);
    http.verify();
  });
});
