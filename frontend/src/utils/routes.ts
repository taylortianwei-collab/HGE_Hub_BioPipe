import type { NavigationItem } from '../types/navigation';

export const ROUTES = {
  root: '/',
  login: '/login',
  register: '/register',
  pipeline: '/pipelines',
  analysis: '/analysis',
  monitor: '/monitor',
  batchDetail: '/batches/:batchId',
  batchDetailExample: '/batches/example-batch',
  projects: '/projects',
  notifications: '/notifications',
  tools: '/tools',
} as const;

export const NAVIGATION_ITEMS: NavigationItem[] = [
  {
    key: 'pipeline',
    label: 'Pipeline Management',
    path: ROUTES.pipeline,
  },
  {
    key: 'monitor',
    label: 'Task Monitor',
    path: ROUTES.monitor,
  },
  {
    key: 'projects',
    label: 'Project Management',
    path: ROUTES.projects,
  },
  {
    key: 'tools',
    label: 'Tools',
    path: ROUTES.tools,
  },
];

export function getSelectedNavigationKey(pathname: string) {
  if (pathname.startsWith(ROUTES.analysis) || pathname.startsWith(ROUTES.pipeline)) {
    return 'pipeline';
  }

  if (pathname.startsWith(ROUTES.monitor)) {
    return 'monitor';
  }

  if (pathname.startsWith('/batches/')) {
    return 'monitor';
  }

  if (pathname.startsWith('/projects')) {
    return 'projects';
  }

  if (pathname.startsWith('/tools')) {
    return 'tools';
  }

  if (pathname.startsWith(ROUTES.notifications)) {
    return '';
  }

  return 'pipeline';
}
