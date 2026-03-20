import apiClient from './axios';
import type { PaginatedResponse } from './users';

export const AUDIT_LOGS_QUERY_KEY = ['audit-logs'] as const;

export type AuditLogRecord = {
  id: number;
  user: number | null;
  user_email: string | null;
  action: string;
  target_type: string;
  target_id: string;
  details: Record<string, unknown> | null;
  ip_address: string;
  created_at: string;
};

export type AuditLogListParams = {
  page?: number;
  pageSize?: number;
  action?: string;
  user?: string;
  dateFrom?: string;
  dateTo?: string;
};

export function createAuditLogsQueryKey(params: AuditLogListParams = {}) {
  return [...AUDIT_LOGS_QUERY_KEY, params] as const;
}

export async function listAuditLogs(params: AuditLogListParams = {}) {
  const searchParams = new URLSearchParams();

  if (params.page) {
    searchParams.set('page', String(params.page));
  }

  if (params.pageSize) {
    searchParams.set('page_size', String(params.pageSize));
  }

  if (params.action?.trim()) {
    searchParams.set('action', params.action.trim());
  }

  if (params.user?.trim()) {
    searchParams.set('user', params.user.trim());
  }

  if (params.dateFrom?.trim()) {
    searchParams.set('date_from', params.dateFrom.trim());
  }

  if (params.dateTo?.trim()) {
    searchParams.set('date_to', params.dateTo.trim());
  }

  const queryString = searchParams.toString();
  const response = await apiClient.get<PaginatedResponse<AuditLogRecord>>(
    `/v1/audit-logs/${queryString ? `?${queryString}` : ''}`,
  );

  return response.data;
}
