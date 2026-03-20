import { render } from '@testing-library/react';
import type { PropsWithChildren, ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import AppProviders from '../providers/AppProviders';

type RenderWithProvidersOptions = {
  initialEntries?: string[];
};

function Providers({ children, initialEntries = ['/'] }: PropsWithChildren<RenderWithProvidersOptions>) {
  return (
    <MemoryRouter
      future={{ v7_relativeSplatPath: true, v7_startTransition: true }}
      initialEntries={initialEntries}
    >
      <AppProviders>{children}</AppProviders>
    </MemoryRouter>
  );
}

export function renderWithProviders(
  ui: ReactElement,
  { initialEntries = ['/'] }: RenderWithProvidersOptions = {},
) {
  return render(ui, {
    wrapper: ({ children }) => <Providers initialEntries={initialEntries}>{children}</Providers>,
  });
}
