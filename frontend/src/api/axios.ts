import axios, { type InternalAxiosRequestConfig } from 'axios';
import type { AxiosError } from 'axios';
import { clearAuthState, getAccessToken } from '../stores/auth';
import { ROUTES } from '../utils/routes';

const apiClient = axios.create({
  baseURL: '/api',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  console.log('📤 Axios Request:', {
    method: config.method?.toUpperCase(),
    url: config.url,
    baseURL: config.baseURL,
    headers: config.headers,
    data: config.data,
    timeout: config.timeout,
  });
  
  const token = getAccessToken();

  if (token) {
    config.headers.set('Authorization', `Bearer ${token}`);
    console.log('📤 Axios Request: Added Authorization header');
  }

  return config;
});

apiClient.interceptors.response.use(
  (response) => {
    console.log('📥 Axios Response:', {
      status: response.status,
      statusText: response.statusText,
      headers: response.headers,
      data: response.data,
      config: {
        method: response.config.method?.toUpperCase(),
        url: response.config.url,
        baseURL: response.config.baseURL,
      }
    });
    return response;
  },
  (error: AxiosError) => {
    console.error('❌ Axios Error:', {
      message: error.message,
      status: error.response?.status,
      statusText: error.response?.statusText,
      headers: error.response?.headers,
      data: error.response?.data,
      config: {
        method: error.config?.method?.toUpperCase(),
        url: error.config?.url,
        baseURL: error.config?.baseURL,
        headers: error.config?.headers,
        data: error.config?.data,
      }
    });
    
    if (error.response?.status === 401) {
      clearAuthState();

      if (typeof window !== 'undefined') {
        const isAuthPage =
          window.location.pathname === ROUTES.login || window.location.pathname === ROUTES.register;

        if (!isAuthPage) {
          window.location.assign(ROUTES.login);
        }
      }
    }

    return Promise.reject(error);
  },
);

export default apiClient;
