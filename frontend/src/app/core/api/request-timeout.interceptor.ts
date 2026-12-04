import { HttpInterceptorFn } from '@angular/common/http';
import { timeout } from 'rxjs';

// Evita que las vistas permanezcan indefinidamente en estado de carga.
export const requestTimeoutInterceptor: HttpInterceptorFn = (request, next) =>
  request.method === 'GET' && request.url.startsWith('/api/')
    ? next(request).pipe(timeout(20000))
    : next(request);
