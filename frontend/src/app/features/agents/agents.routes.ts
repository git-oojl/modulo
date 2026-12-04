import { Routes } from '@angular/router';
import { roleGuard } from '../../core/auth/role.guard';
import { AgentDirectoryPageComponent } from './pages/agent-directory-page/agent-directory-page.component';
import { AgentDetailPageComponent } from './pages/agent-detail-page/agent-detail-page.component';

export const agentsRoutes: Routes = [
  { path: 'asesores/:id', component: AgentDetailPageComponent, canActivate: [roleGuard], data: { roles: ['gerencia', 'administrador'] } },
  {
    path: 'asesores',
    component: AgentDirectoryPageComponent,
    canActivate: [roleGuard],
    runGuardsAndResolvers: 'always',
    data: { roles: ['gerencia', 'administrador'] },
  },
];
