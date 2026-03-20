export type AuthUser = {
  id: number;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  date_joined: string;
};

export type TokenPair = {
  access: string;
  refresh: string;
};
