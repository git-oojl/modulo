import { CdkDrag, CdkDragDrop, CdkDragHandle, CdkDropList, moveItemInArray } from '@angular/cdk/drag-drop';
import { ChangeDetectionStrategy, Component, EventEmitter, Input, OnDestroy, Output, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { PropertiesApiService, PropertyMediaDto } from '../../data-access/properties-api.service';

interface Photo { key: string; url: string; name: string; id?: string; file?: File; }

@Component({
  selector: 'app-photo-gallery',
  imports: [CdkDrag, CdkDragHandle, CdkDropList],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './photo-gallery.component.html',
  styleUrl: './photo-gallery.component.scss',
})
export class PhotoGalleryComponent implements OnDestroy {
  private readonly api = inject(PropertiesApiService);
  @Input() propertyId: string | null = null;
  @Input() disabled = false;
  @Input() set media(value: PropertyMediaDto[]) {
    const photos = value.filter(item => !/\.pdf(?:[?#]|$)/i.test(item.file));
    photos.sort((a, b) => Number(b.is_cover) - Number(a.is_cover) || a.sort_order - b.sort_order);
    this.photos.set(photos.map(item => ({ key: item.id, id: item.id, url: item.file, name: item.alt_text || 'Fotografía de propiedad' })));
  }
  @Output() busyChange = new EventEmitter<boolean>();
  readonly photos = signal<Photo[]>([]);
  readonly busy = signal(false);
  readonly error = signal('');
  private orderNeedsSync = false;
  private nextKey = 0;

  select(event: Event): void {
    const input = event.target as HTMLInputElement;
    const selected = Array.from(input.files ?? []);
    input.value = '';
    if (!selected.length || this.busy() || this.disabled) return;
    const valid = selected.filter(file => ['image/jpeg', 'image/png', 'image/webp'].includes(file.type) && file.size <= 10 * 1024 * 1024);
    this.error.set(valid.length < selected.length ? 'Algunas fotos no se añadieron. Usa JPEG, PNG o WEBP de hasta 10 MB.' : '');
    this.photos.update(items => [...items, ...valid.map(file => ({ key: `pending-${++this.nextKey}`, url: URL.createObjectURL(file), name: file.name, file }))]);
    if (this.propertyId && valid.length) void this.uploadPending(this.propertyId).then(success => {
      if (success && valid.length < selected.length) this.error.set('Algunas fotos no se añadieron. Usa JPEG, PNG o WEBP de hasta 10 MB.');
    });
  }

  async uploadPending(id: string): Promise<boolean> {
    if (this.busy() || this.disabled) return false;
    this.setBusy(true);
    let failed = false;
    for (const photo of this.photos().filter(item => item.file)) {
      try {
        const saved = await firstValueFrom(this.api.uploadMedia(id, photo.file!, photo.name));
        URL.revokeObjectURL(photo.url);
        this.photos.update(items => items.map(item => item.key === photo.key ? { key: saved.id, id: saved.id, url: saved.file, name: saved.alt_text || photo.name } : item));
        this.orderNeedsSync = true;
      } catch { failed = true; }
    }
    if (this.orderNeedsSync) {
      try { await this.syncOrder(id); } catch { failed = true; }
    }
    this.error.set(failed ? 'No se pudieron guardar todas las fotos o su orden. Las fotos pendientes siguen aquí; inténtalo de nuevo.' : '');
    this.setBusy(false);
    return !failed;
  }

  drop(event: CdkDragDrop<Photo[]>): void { void this.move(event.previousIndex, event.currentIndex); }
  async move(from: number, to: number): Promise<void> {
    if (this.busy() || this.disabled || from === to || to < 0 || to >= this.photos().length) return;
    const previous = [...this.photos()]; const next = [...previous];
    moveItemInArray(next, from, to); this.photos.set(next); this.error.set('');
    if (!this.propertyId || !next.some(item => item.id)) return;
    this.setBusy(true);
    try { await this.syncOrder(this.propertyId); }
    catch { this.photos.set(previous); this.error.set('No se pudo guardar el orden. Recarga la página si las fotos cambiaron en otra sesión.'); }
    finally { this.setBusy(false); }
  }

  async remove(photo: Photo): Promise<void> {
    if (this.busy() || this.disabled) return;
    if (photo.id && !confirm('¿Quitar esta fotografía de la propiedad?')) return;
    this.error.set(''); this.setBusy(true);
    try {
      if (photo.id && this.propertyId) await firstValueFrom(this.api.deleteMedia(this.propertyId, photo.id));
      if (photo.file) URL.revokeObjectURL(photo.url);
      this.photos.update(items => items.filter(item => item.key !== photo.key));
    } catch { this.error.set('No se pudo quitar la fotografía.'); }
    finally { this.setBusy(false); }
  }

  ngOnDestroy(): void { for (const photo of this.photos()) if (photo.file) URL.revokeObjectURL(photo.url); }
  private async syncOrder(id: string): Promise<void> {
    const ids = this.photos().flatMap(item => item.id ? [item.id] : []);
    if (ids.length) await firstValueFrom(this.api.reorderPhotos(id, ids));
    this.orderNeedsSync = false;
  }
  private setBusy(value: boolean): void { this.busy.set(value); this.busyChange.emit(value); }
}
