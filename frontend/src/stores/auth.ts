import type { AuthUser, TokenPair } from '../types/auth';

export const ACCESS_TOKEN_STORAGE_KEY = 'auth.accessToken';
export const REFRESH_TOKEN_STORAGE_KEY = 'auth.refreshToken';
export const AUTH_USER_STORAGE_KEY = 'auth.user';

export function getAccessToken() {
  if (typeof window === 'undefined') {
    return null;
  }

  const token = window.localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY);
  console.log('🔍 AuthStore: getAccessToken - token:', token ? 'exists' : 'null');
  return token;
}

export function getRefreshToken() {
  if (typeof window === 'undefined') {
    return null;
  }

  return window.localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
}

export function setTokens(tokens: TokenPair) {
  if (typeof window === 'undefined') {
    return;
  }

  console.log('🔍 AuthStore: setTokens - saving tokens:', {
    access: tokens.access ? 'exists' : 'null',
    refresh: tokens.refresh ? 'exists' : 'null'
  });
  
  window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, tokens.access);
  window.localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, tokens.refresh);
  
  console.log('✅ AuthStore: setTokens - tokens saved to localStorage');
}

export function setAuthUser(user: AuthUser) {
  if (typeof window === 'undefined') {
    return;
  }

  window.localStorage.setItem(AUTH_USER_STORAGE_KEY, JSON.stringify(user));
}

export function getAuthUser() {
  if (typeof window === 'undefined') {
    return null;
  }

  const serializedUser = window.localStorage.getItem(AUTH_USER_STORAGE_KEY);
  if (!serializedUser) {
    return null;
  }

  try {
    return JSON.parse(serializedUser) as AuthUser;
  } catch {
    return null;
  }
}

export function clearAuthState() {
  if (typeof window === 'undefined') {
    return;
  }

  console.log('🔍 AuthStore: clearAuthState - clearing all auth data');
  window.localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
  window.localStorage.removeItem(AUTH_USER_STORAGE_KEY);
  console.log('✅ AuthStore: clearAuthState - auth state cleared');
}

export function isAuthenticated() {
  return Boolean(getAccessToken());
}
