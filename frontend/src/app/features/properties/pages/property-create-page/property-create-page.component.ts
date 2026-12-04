import { ChangeDetectionStrategy, Component, HostListener, ViewChild, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { PropertiesApiService } from '../../data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { UserReference } from '../../../../core/api/api.models';
import { PhotoGalleryComponent } from '../../components/photo-gallery/photo-gallery.component';
import { firstValueFrom } from 'rxjs';
@Component({
  selector: 'app-property-create-page',
  imports: [FormsModule, RouterLink, PhotoGalleryComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './property-create-page.component.html',
  styleUrl: './property-create-page.component.scss',
})
export class PropertyCreatePageComponent {
  private readonly api = inject(PropertiesApiService);
  private readonly router = inject(Router);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  readonly agents = signal<UserReference[]>([]);
  readonly error = signal('');
  readonly saving = signal(false);
  readonly photoBusy = signal(false);
  readonly createdId = signal<string | null>(null);
  readonly createdStatus = signal<'activa' | 'borrador' | null>(null);
  readonly leavePrompt = signal(false);
  @ViewChild(PhotoGalleryComponent) gallery?: PhotoGalleryComponent;
  private leaveResolver?: (leave: boolean) => void;
  private allowLeave = false;
  form = {
    title: '', type: 'casa' as const, operation: 'venta' as const,
    status: 'activa' as 'activa' | 'borrador', price: '', currency: 'MXN', city: 'Tijuana',
    neighborhood: '', address: '', public_location: '', description: '',
    is_public: false, advisor_id: '',
    bedrooms: null as number | null, bathrooms: null as number | null, parking_spaces: null as number | null,
    area_m2: null as number | null, land_area_m2: null as number | null,
  };
  private readonly initialForm = JSON.stringify(this.form);

  constructor() {
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los asesores.') });
  }

  async save(draft = false): Promise<void> {
    if (await this.persist(draft)) {
      this.allowLeave = true;
      await this.router.navigate(['/app/propiedades', this.createdId()]);
    }
  }

  canLeave(): boolean | Promise<boolean> {
    if (this.allowLeave || (!this.createdId() && JSON.stringify(this.form) === this.initialForm && !this.gallery?.photos().length)) return true;
    if (this.saving() || this.photoBusy() || this.leaveResolver) return false;
    this.error.set(''); this.leavePrompt.set(true);
    return new Promise(resolve => { this.leaveResolver = resolve; });
  }

  @HostListener('window:beforeunload', ['$event'])
  beforeUnload(event: BeforeUnloadEvent): void {
    if (!this.allowLeave && (this.createdId() || JSON.stringify(this.form) !== this.initialForm || this.gallery?.photos().length)) { event.preventDefault(); event.returnValue = true; }
  }

  async saveDraftAndLeave(): Promise<void> {
    if (await this.persist(this.createdStatus() !== 'activa')) this.finishLeaving(true);
  }
  finishLeaving(leave: boolean): void {
    if (this.saving() || this.photoBusy()) return;
    this.leavePrompt.set(false);
    const resolve = this.leaveResolver; this.leaveResolver = undefined;
    resolve?.(leave);
  }

  private async persist(draft: boolean): Promise<boolean> {
    if (this.saving() || this.photoBusy()) return false;
    this.error.set('');
    if (!this.form.title.trim()) { this.error.set('Escribe un título para guardar la propiedad.'); return false; }
    if (!draft && (!this.form.city.trim() || this.form.price === '' || this.form.price == null || (this.auth.hasAnyRole(['gerencia', 'administrador']) && !this.form.advisor_id))) {
      this.error.set('Para registrar la propiedad, completa el precio, la ciudad y el agente responsable.'); return false;
    }
    this.saving.set(true);
    const payload = { ...this.form, title: this.form.title.trim(), status: draft ? 'borrador' as const : 'activa' as const, price: this.form.price === '' || this.form.price == null ? '0' : String(this.form.price), area_m2: this.form.area_m2 == null ? null : String(this.form.area_m2), land_area_m2: this.form.land_area_m2 == null ? null : String(this.form.land_area_m2), advisor_id: this.form.advisor_id || undefined };
    try {
      let id = this.createdId();
      if (id) await firstValueFrom(this.api.update(id, payload));
      else { const property = await firstValueFrom(this.api.create(payload)); id = property.id; this.createdId.set(id); }
      this.createdStatus.set(payload.status);
      if (this.gallery && !(await this.gallery.uploadPending(id))) {
        this.error.set('La propiedad se guardó, pero algunas fotos no se pudieron subir. Reintenta antes de salir.');
        return false;
      }
      return true;
    } catch { this.error.set('No se pudo guardar la propiedad. Revisa los datos e inténtalo de nuevo.'); return false; }
    finally { this.saving.set(false); }
  }
}
