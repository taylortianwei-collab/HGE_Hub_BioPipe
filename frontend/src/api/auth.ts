import apiClient from './axios';
import type { AuthUser, TokenPair } from '../types/auth';

export type RegisterPayload = {
  email: string;
  password: string;
  password_confirm: string;
};

export type LoginPayload = {
  email: string;
  password: string;
};

export async function registerUser(payload: RegisterPayload) {
  const response = await apiClient.post<AuthUser>('/v1/auth/register/', payload);
  return response.data;
}

export async function loginUser(payload: LoginPayload) {
  console.log('🔍 AuthAPI: loginUser called with payload:', payload);
  try {
    const response = await apiClient.post<TokenPair>('/v1/auth/login/', payload);
    console.log('✅ AuthAPI: loginUser response received:', response.data);
    return response.data;
  } catch (error) {
    console.error('❌ AuthAPI: loginUser error:', error);
    throw error;
  }
}

export async function refreshAccessToken(refresh: string) {
  const response = await apiClient.post<Pick<TokenPair, 'access'>>('/v1/auth/refresh/', { refresh });
  return response.data;
}

export async function getCurrentUserProfile() {
  console.log('🔍 AuthAPI: getCurrentUserProfile called');
  try {
    const response = await apiClient.get<AuthUser>('/v1/auth/profile/');
    console.log('✅ AuthAPI: getCurrentUserProfile response received:', response.data);
    return response.data;
  } catch (error) {
    console.error('❌ AuthAPI: getCurrentUserProfile error:', error);
    throw error;
  }
}
