import { Pipe, PipeTransform } from '@angular/core';

const LABELS: Record<string, string> = {
  captacion: 'Captación', no_asistio: 'No asistió', cliente_activo: 'Cliente activo',
  cliente_cerrado: 'Cliente cerrado', reportada_pagada: 'Reportada / pagada',
  contacto_personal: 'Contacto personal', sitio_web: 'Sitio web', recomendacion: 'Recomendación',
  redes_sociales: 'Redes sociales', llamada: 'Llamada', reunion: 'Reunión',
  administrador: 'Administrador', gerencia: 'Gerencia', asesor: 'Agente',
  comercial: 'Local comercial', otro: 'Otro',
};

@Pipe({ name: 'displayLabel', standalone: true })
export class DisplayLabelPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (!value) return '—';
    if (LABELS[value]) return LABELS[value];
    const text = value.replace(/_/g, ' ');
    return text.charAt(0).toLocaleUpperCase('es-MX') + text.slice(1);
  }
}
