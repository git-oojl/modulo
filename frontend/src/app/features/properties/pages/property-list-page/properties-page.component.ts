import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { PropertiesApiService, PropertyDto } from '../../data-access/properties-api.service';

export interface Propiedad {
  id: number | string;
  clave: string;
  titulo: string;
  direccion: string;
  sector: string;
  operacion: string;
  tipo: string;
  precio: string;
  agente: string;
  estado: string; // Publicadas, En proceso, etc.
  imagen?: string;
}

@Component({
  selector: 'app-properties-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './properties-page.component.html',
  styleUrl: './properties-page.component.scss',
})
export class PropertiesPageComponent {
  private readonly api = inject(PropertiesApiService);
  propiedades: Propiedad[] = [];
  loading = false;
  loadError = '';

  constructor() {
    this.loadProperties();
  }

  loadProperties(): void {
    this.loading = true;
    this.loadError = '';
    this.api.list().subscribe({
      next: ({ results }) => { this.propiedades = results.map((property) => this.toRow(property)); },
      complete: () => { this.loading = false; },
      error: () => { this.loading = false; this.loadError = 'No se pudo cargar el inventario. Comprueba la conexión e inténtalo de nuevo.'; },
    });
  }

  // --- VARIABLES DE FILTROS ---
  filtroBusqueda = '';
  filtroSector = '';
  filtroOperacion = '';
  filtroTipo = '';
  filtroAgente = '';
  filtroEstado = 'Publicadas'; // Pestaña activa por defecto

  // --- VARIABLES DE PAGINACIÓN ---
  paginaActual = 1;
  itemsPorPagina = 5;

  // --- VARIABLES DEL MODAL ---
  modalAbierto = false;
  esEdicion = false;
  propiedadForm: Propiedad = this.limpiarFormulario();

  // --- GETTERS PARA PESTAÑAS (Tabs) ---
  get estadosTabs() {
    return [
      { nombre: 'Publicadas', cantidad: this.contarPorEstado('Publicadas') },
      { nombre: 'En proceso', cantidad: this.contarPorEstado('En proceso') },
      { nombre: 'Reservadas', cantidad: this.contarPorEstado('Reservadas') },
      { nombre: 'Vendidas', cantidad: this.contarPorEstado('Vendidas') },
      { nombre: 'Archivadas', cantidad: this.contarPorEstado('Archivadas') },
    ];
  }

  contarPorEstado(estado: string): number {
    return this.propiedades.filter((p) => p.estado === estado).length;
  }

  cambiarEstado(estado: string) {
    this.filtroEstado = estado;
    this.paginaActual = 1; // Reiniciar a la página 1
  }

  // --- GETTERS PARA SELECTS (Filtros dinámicos) ---
  get sectoresUnicos() {
    return [...new Set(this.propiedades.map((p) => p.sector))].sort();
  }
  get operacionesUnicas() {
    return [...new Set(this.propiedades.map((p) => p.operacion))].sort();
  }
  get tiposUnicos() {
    return [...new Set(this.propiedades.map((p) => p.tipo))].sort();
  }
  get agentesUnicos() {
    return [...new Set(this.propiedades.map((p) => p.agente))].sort();
  }

  // --- LÓGICA DE FILTRADO PRINCIPAL ---
  get propiedadesFiltradas(): Propiedad[] {
    return this.propiedades.filter((p) => {
      // 1. Filtro por pestaña (estado)
      const coincideEstado = p.estado === this.filtroEstado;

      // 2. Filtro por buscador
      const termino = this.filtroBusqueda.toLowerCase();
      const coincideBusqueda =
        p.clave.toLowerCase().includes(termino) ||
        p.titulo.toLowerCase().includes(termino) ||
        p.direccion.toLowerCase().includes(termino);

      // 3. Filtros de dropdowns
      const coincideSector = this.filtroSector ? p.sector === this.filtroSector : true;
      const coincideOperacion = this.filtroOperacion ? p.operacion === this.filtroOperacion : true;
      const coincideTipo = this.filtroTipo ? p.tipo === this.filtroTipo : true;
      const coincideAgente = this.filtroAgente ? p.agente === this.filtroAgente : true;

      return (
        coincideEstado &&
        coincideBusqueda &&
        coincideSector &&
        coincideOperacion &&
        coincideTipo &&
        coincideAgente
      );
    });
  }

  // --- LÓGICA DE PAGINACIÓN ---
  get totalPaginas(): number {
    return Math.ceil(this.propiedadesFiltradas.length / this.itemsPorPagina) || 1;
  }

  get propiedadesPaginadas(): Propiedad[] {
    const inicio = (this.paginaActual - 1) * this.itemsPorPagina;
    return this.propiedadesFiltradas.slice(inicio, inicio + this.itemsPorPagina);
  }

  get inicioMostrar(): number {
    return this.propiedadesFiltradas.length === 0
      ? 0
      : (this.paginaActual - 1) * this.itemsPorPagina + 1;
  }

  get finMostrar(): number {
    const fin = this.paginaActual * this.itemsPorPagina;
    return fin > this.propiedadesFiltradas.length ? this.propiedadesFiltradas.length : fin;
  }

  irAPagina(pagina: number) {
    if (pagina >= 1 && pagina <= this.totalPaginas) {
      this.paginaActual = pagina;
    }
  }

  // --- ACCIONES DE FILTROS ---
  reiniciarPagina() {
    this.paginaActual = 1;
  }

  limpiarFiltros() {
    this.filtroBusqueda = '';
    this.filtroSector = '';
    this.filtroOperacion = '';
    this.filtroTipo = '';
    this.filtroAgente = '';
    this.paginaActual = 1;
  }

  // --- LÓGICA DEL MODAL (CRUD) ---
  abrirModalCrear() {
    this.esEdicion = false;
    this.propiedadForm = this.limpiarFormulario();
    // Asignamos el estado de la pestaña actual por defecto
    this.propiedadForm.estado = this.filtroEstado;
    this.modalAbierto = true;
  }

  abrirModalEditar(propiedad: Propiedad) {
    this.esEdicion = true;
    // Clonamos el objeto para no modificar la tabla hasta guardar
    this.propiedadForm = { ...propiedad };
    this.modalAbierto = true;
  }

  cerrarModal() {
    this.modalAbierto = false;
  }

  guardarPropiedad() {
    const payload = {
      title: this.propiedadForm.titulo,
      type: this.toApiType(this.propiedadForm.tipo),
      operation: this.toApiOperation(this.propiedadForm.operacion),
      status: this.toApiStatus(this.propiedadForm.estado),
      price: String(this.propiedadForm.precio || 0).replace(/[^0-9.]/g, ''),
      currency: this.propiedadForm.precio.includes('USD') ? 'USD' : 'MXN',
      city: this.propiedadForm.direccion || 'Tijuana',
      neighborhood: this.propiedadForm.sector,
      address: this.propiedadForm.direccion,
      public_location: this.propiedadForm.sector,
      is_public: this.toApiStatus(this.propiedadForm.estado) === 'activa',
    };
    const request = this.esEdicion ? this.api.update(String(this.propiedadForm.id), payload) : this.api.create(payload);
    request.subscribe({ next: () => { this.loadProperties(); this.cerrarModal(); } });
    return;

    if (this.esEdicion) {
      // Buscar el índice y actualizar
      const index = this.propiedades.findIndex((p) => p.id === this.propiedadForm.id);
      if (index !== -1) {
        this.propiedades[index] = { ...this.propiedadForm };
      }
    } else {
      // Crear nueva
      const nuevoId =
        this.propiedades.length > 0 ? Math.max(...this.propiedades.map((p) => Number(p.id) || 0)) + 1 : 1;
      this.propiedades.push({ ...this.propiedadForm, id: nuevoId });
    }
    this.cerrarModal();
  }

  eliminarPropiedad(id: number | string) {
    if (confirm('¿Estás seguro de eliminar esta propiedad?')) {
      this.api.archive(String(id)).subscribe({ next: () => {
        this.propiedades = this.propiedades.filter((p) => p.id !== id);
        if (this.propiedadesPaginadas.length === 0 && this.paginaActual > 1) this.paginaActual--;
      } });
      // Si la página actual queda vacía después de borrar, retrocedemos una página
      if (this.propiedadesPaginadas.length === 0 && this.paginaActual > 1) {
        this.paginaActual--;
      }
    }
  }

  private limpiarFormulario(): Propiedad {
    return {
      id: 0,
      clave: '',
      titulo: '',
      direccion: '',
      sector: '',
      operacion: '',
      tipo: '',
      precio: '',
      agente: '',
      estado: 'Publicadas',
    };
  }

  private toRow(property: PropertyDto): Propiedad {
    return {
      id: property.id,
      clave: property.id.slice(0, 8).toUpperCase(),
      titulo: property.title,
      direccion: property.address || property.public_location || property.city,
      sector: property.neighborhood || property.city,
      operacion: property.operation,
      tipo: property.type,
      precio: new Intl.NumberFormat('es-MX', { style: 'currency', currency: property.currency || 'MXN' }).format(Number(property.price)),
      agente: property.advisor?.display_name ?? 'Sin asignar',
      estado: this.toDisplayStatus(property.status),
      imagen: property.media.find((media) => media.is_cover)?.file,
    };
  }

  private toApiStatus(value: string): 'borrador' | 'activa' | 'reservada' | 'cerrada' | 'archivada' {
    const labels: Record<string, 'borrador' | 'activa' | 'reservada' | 'cerrada' | 'archivada'> = { Publicadas: 'activa', 'En proceso': 'borrador', Vendidas: 'cerrada', Archivadas: 'archivada', Reservadas: 'reservada' };
    return labels[value] ?? (['borrador', 'activa', 'reservada', 'cerrada', 'archivada'].includes(value) ? value as 'borrador' | 'activa' | 'reservada' | 'cerrada' | 'archivada' : 'borrador');
  }

  private toDisplayStatus(value: PropertyDto['status']): string {
    const labels: Record<PropertyDto['status'], string> = {
      activa: 'Publicadas',
      borrador: 'En proceso',
      reservada: 'Reservadas',
      cerrada: 'Vendidas',
      archivada: 'Archivadas',
    };
    return labels[value];
  }

  private toApiType(value: string): 'casa' | 'departamento' | 'terreno' | 'oficina' | 'comercial' | 'otro' {
    const normalized = value.toLowerCase();
    if (normalized.includes('casa') || normalized.includes('residencial')) return 'casa';
    if (normalized.includes('depto') || normalized.includes('departamento')) return 'departamento';
    if (normalized.includes('terreno')) return 'terreno';
    if (normalized.includes('comercial') || normalized.includes('local')) return 'comercial';
    return 'otro';
  }

  private toApiOperation(value: string): 'venta' | 'renta' {
    return value.toLowerCase() === 'renta' ? 'renta' : 'venta';
  }
}
