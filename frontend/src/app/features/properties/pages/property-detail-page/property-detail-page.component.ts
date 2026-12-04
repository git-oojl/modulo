import { ChangeDetectionStrategy, Component, ElementRef, ViewChild, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { PropertyDto, PropertiesApiService } from '../../data-access/properties-api.service';
import { DisplayLabelPipe } from '../../../../shared/formatting/display-label.pipe';
import { formatMoney, formatNumber } from '../../../../shared/formatting/format-number';
import { AuthService } from '../../../../core/auth/auth.service';
@Component({
  selector: 'app-property-detail-page',
  imports: [RouterLink, DisplayLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './property-detail-page.component.html',
  styleUrl: './property-detail-page.component.scss',
})
export class PropertyDetailPageComponent {
  private readonly api = inject(PropertiesApiService);
  private readonly route = inject(ActivatedRoute);
  readonly auth = inject(AuthService);
  readonly property = signal<PropertyDto | null>(null);
  readonly error = signal('');
  readonly selectedPhoto = signal(0);
  readonly formatMoney = formatMoney;
  readonly formatNumber = formatNumber;
  @ViewChild('viewer') viewer?: ElementRef<HTMLDialogElement>;

  get photos() { return this.property()?.media.filter((media) => !/\.pdf(?:[?#]|$)/i.test(media.file)).sort((a, b) => Number(b.is_cover) - Number(a.is_cover)) ?? []; }
  get documents() { return this.property()?.media.filter((media) => /\.pdf(?:[?#]|$)/i.test(media.file)) ?? []; }
  openViewer(index: number): void { this.selectedPhoto.set(index); this.viewer?.nativeElement.showModal(); }
  movePhoto(step: number): void { const total = this.photos.length; if (total) this.selectedPhoto.update((index) => (index + step + total) % total); }

  constructor() {
    const id = this.route.snapshot.paramMap.get('id');
    if (id) {
      this.api.get(id).subscribe({
        next: (property) => this.property.set(property),
        error: () => this.error.set('No se encontró la propiedad o no tienes permiso para verla.'),
      });
    }
  }
}
