import { ChangeDetectionStrategy, ChangeDetectorRef, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { PropertiesApiService, PropertyMediaDto } from '../../data-access/properties-api.service';
import { AgentsApiService } from '../../../agents/data-access/agents-api.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { UserReference } from '../../../../core/api/api.models';
import { PhotoGalleryComponent } from '../../components/photo-gallery/photo-gallery.component';
@Component({
  selector: 'app-property-edit-page',
  imports: [FormsModule, RouterLink, PhotoGalleryComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './property-edit-page.component.html',
  styleUrl: './property-edit-page.component.scss',
})
export class PropertyEditPageComponent {
  private readonly api = inject(PropertiesApiService);
  private readonly agentsApi = inject(AgentsApiService);
  readonly auth = inject(AuthService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  readonly error = signal('');
  readonly agents = signal<UserReference[]>([]);
  readonly photos = signal<PropertyMediaDto[]>([]);
  readonly documents = signal<PropertyMediaDto[]>([]);
  readonly mediaBusy = signal(false);
  readonly documentBusy = signal(false);
  readonly originalStatus = signal('');
  featuresText = '';
  readonly id = this.route.snapshot.paramMap.get('id') ?? '';
  form: any = null;
  constructor() {
    if (this.id) this.api.get(this.id).subscribe({ next: (property) => { this.originalStatus.set(property.status); this.form = { ...property, advisor_id: property.advisor?.id ?? null, price: String(Number(property.price)) }; this.featuresText = property.features.join('\n'); this.photos.set(property.media.filter(item => !/\.pdf(?:[?#]|$)/i.test(item.file))); this.documents.set(property.media.filter(item => /\.pdf(?:[?#]|$)/i.test(item.file))); this.changeDetector.markForCheck(); }, error: () => this.error.set('No se pudo cargar la propiedad.') });
    if (this.auth.hasAnyRole(['gerencia', 'administrador'])) this.agentsApi.list().subscribe({ next: ({ results }) => this.agents.set(results), error: () => this.error.set('No se pudieron cargar los agentes.') });
  }
  currentAgentIsInactive(): boolean { return !!this.form?.advisor && !this.agents().some(agent => agent.id === this.form.advisor.id); }
  save(): void { if (this.form) this.api.update(this.id, { ...this.form, features: this.featuresText.split('\n').map(item => item.trim()).filter(Boolean), is_public: this.form.status === 'activa' && this.form.is_public }).subscribe({ next: () => void this.router.navigate(['/app/propiedades', this.id]), error: () => this.error.set('No se pudo guardar los cambios. Revisa los datos.') }); }
  uploadDocument(event: Event): void {
    const input = event.target as HTMLInputElement; const file = input.files?.[0];
    if (!file || this.mediaBusy() || this.documentBusy()) return;
    this.documentBusy.set(true); this.error.set('');
    this.api.uploadMedia(this.id, file, file.name).subscribe({ next: item => { this.documents.update(items => [...items, item]); this.documentBusy.set(false); input.value = ''; }, error: () => { this.error.set('No se pudo subir el documento. Usa un PDF de hasta 10 MB.'); this.documentBusy.set(false); input.value = ''; } });
  }
  removeMedia(media: PropertyMediaDto): void {
    if (this.mediaBusy() || this.documentBusy() || !confirm('¿Quitar este archivo de la propiedad?')) return;
    this.documentBusy.set(true); this.error.set('');
    this.api.deleteMedia(this.id, media.id).subscribe({ next: () => { this.documents.update(items => items.filter(item => item.id !== media.id)); this.documentBusy.set(false); }, error: () => { this.error.set('No se pudo quitar el archivo.'); this.documentBusy.set(false); } });
  }
}
