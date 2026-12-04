import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { PropertiesPageComponent } from './properties-page.component';

describe('property list', () => {
  it('renders results without a click', async () => {
    TestBed.configureTestingModule({ imports: [PropertiesPageComponent], providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    const fixture = TestBed.createComponent(PropertiesPageComponent);
    fixture.autoDetectChanges();
    TestBed.inject(HttpTestingController).expectOne('/api/v1/properties/').flush({ count: 1, next: null, previous: null, results: [{ id: 'example', title: 'Casa en Tijuana', address: 'Tijuana', city: 'Tijuana', neighborhood: '', operation: 'venta', type: 'casa', price: '1000000', currency: 'MXN', advisor: null, status: 'activa', media: [] }] });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('Casa en Tijuana');
  });
});
