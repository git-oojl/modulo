import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { UsersApiService, AccessRequestDto } from '../../data-access/users-api.service';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';

type RequestFilter = 'pendientes' | 'todas';

@Component({
  selector: 'app-access-request-list-page',
  imports: [DisplayLabelPipe, CommonModule, RouterLink, FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './access-request-list-page.component.html',
  styleUrl: './access-request-list-page.component.scss',
})
export class AccessRequestListPageComponent {
  private readonly usersApi = inject(UsersApiService);
  readonly filter = signal<RequestFilter>('pendientes');
  readonly requests = signal<AccessRequestDto[]>([]);
  readonly error = signal('');
  readonly selected = signal<AccessRequestDto | null>(null);
  account: { username: string; password: string; role: 'asesor' | 'gerencia' | 'administrador' } = { username: '', password: '', role: 'asesor' };
  constructor() { this.reload(); }
  readonly pendingCount = computed(
    () => this.requests().filter((request) => request.status === 'pendiente').length,
  );
  readonly visibleRequests = computed(() => {
    const requests = this.requests();
    return this.filter() === 'pendientes'
      ? requests.filter((request) => request.status === 'pendiente')
      : requests;
  });

  setFilter(filter: RequestFilter): void {
    this.filter.set(filter);
  }

  reload(): void { this.usersApi.listRequests().subscribe({ next: ({ results }) => this.requests.set(results), error: () => this.error.set('No se pudieron cargar las solicitudes.') }); }
  updateStatus(id: string, status: 'aprobada' | 'rechazada'): void {
    if (status === 'aprobada') { const selected = this.requests().find(item => item.id === id); if (selected) { this.account = { username: '', password: '', role: 'asesor' }; this.selected.set(selected); } return; }
    this.usersApi.rejectRequest(id).subscribe({ next: (updated) => this.requests.update((items) => items.map((item) => item.id === id ? updated : item)), error: () => this.error.set('No se pudo actualizar la solicitud.') });
  }
  approve(): void {
    const selected = this.selected();
    if (!selected) return;
    this.error.set('');
    this.usersApi.approveRequest(selected.id, this.account).subscribe({
      next: (updated) => { this.requests.update(items => items.map(item => item.id === selected.id ? updated : item)); this.selected.set(null); this.account.password = ''; },
      error: (response) => this.error.set(response.error?.detail || 'No se pudo crear el usuario. Revisa el usuario, el correo y la contraseña.'),
    });
  }
}
