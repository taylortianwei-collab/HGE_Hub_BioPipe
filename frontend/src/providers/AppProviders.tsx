import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntdApp, ConfigProvider } from 'antd';
import { type PropsWithChildren, useState } from 'react';

function AppProviders({ children }: PropsWithChildren) {
  const isTestMode = import.meta.env.MODE === 'test';

  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            gcTime: isTestMode ? Number.POSITIVE_INFINITY : undefined,
            refetchOnWindowFocus: false,
            retry: false,
          },
          mutations: {
            gcTime: isTestMode ? Number.POSITIVE_INFINITY : undefined,
          },
        },
      }),
  );

  return (
    <ConfigProvider>
      <AntdApp>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </AntdApp>
    </ConfigProvider>
  );
}

export default AppProviders;
