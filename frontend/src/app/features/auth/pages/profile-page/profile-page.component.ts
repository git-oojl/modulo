import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../../../core/auth/auth.service';

interface Profile {
  id: string; username: string; role: 'asesor' | 'gerencia' | 'administrador'; display_name: string;
  first_name: string; last_name: string; email: string; phone: string; license_number: string;
}

@Component({
  selector: 'app-profile-page',
  imports: [DisplayLabelPipe, FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './profile-page.component.html',
  styleUrl: './profile-page.component.scss',
})
export class ProfilePageComponent {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);
  readonly profile = signal<Profile | null>(null);
  readonly error = signal('');
  readonly saved = signal(false);
  readonly loading = signal(true);
  readonly saving = signal(false);

  constructor() { this.load(); }

  load(): void {
    this.loading.set(true);
    this.error.set('');
    this.http.get<Profile>('/api/v1/auth/profile/').subscribe({
      next: (profile) => { this.profile.set(profile); this.loading.set(false); },
      error: () => { this.error.set('No se pudo cargar tu perfil.'); this.loading.set(false); },
    });
  }

  save(): void {
    const profile = this.profile();
    if (!profile || this.saving()) return;
    this.error.set(''); this.saved.set(false); this.saving.set(true);
    const { first_name, last_name, email, phone, license_number } = profile;
    this.http.patch<Profile>('/api/v1/auth/profile/', { first_name, last_name, email, phone, license_number }).subscribe({
      next: (updated) => {
        this.profile.set(updated);
        this.auth.setRealUser({ id: updated.id, displayName: updated.display_name, role: updated.role });
        this.saved.set(true); this.saving.set(false);
      },
      error: (error: HttpErrorResponse) => {
        const message = error.error?.email;
        this.error.set(Array.isArray(message) ? message[0] : 'No se pudieron guardar los cambios. Revisa tus datos e inténtalo de nuevo.');
        this.saving.set(false);
      },
    });
  }
}
