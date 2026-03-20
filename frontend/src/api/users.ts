import apiClient from './axios';

export const USERS_QUERY_KEY = ['users'] as const;

export type UserAdminRecord = {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  date_joined: string;
  last_login: string | null;
};

export type PaginatedResponse<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type UserListParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  isActive?: boolean;
};

export function createUsersQueryKey(params: UserListParams = {}) {
  return [...USERS_QUERY_KEY, params] as const;
}

export async function listUsers(params: UserListParams = {}) {
  const searchParams = new URLSearchParams();

  if (params.page) {
    searchParams.set('page', String(params.page));
  }

  if (params.pageSize) {
    searchParams.set('page_size', String(params.pageSize));
  }

  if (params.isActive !== undefined) {
    searchParams.set('is_active', String(params.isActive));
  }

  const normalizedSearch = params.search?.trim();
  if (normalizedSearch) {
    searchParams.set('search', normalizedSearch);
  }

  const queryString = searchParams.toString();
  const response = await apiClient.get<PaginatedResponse<UserAdminRecord>>(
    `/v1/users/${queryString ? `?${queryString}` : ''}`,
  );

  return response.data;
}

export async function toggleUserActive(userId: number) {
  const response = await apiClient.post<Pick<UserAdminRecord, 'email' | 'id' | 'is_active'>>(
    `/v1/users/${userId}/toggle-active/`,
  );

  return response.data;
}
