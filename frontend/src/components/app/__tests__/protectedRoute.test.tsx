import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ProtectedRoute } from '../ProtectedRoute';

vi.mock('../../../contexts/AuthContext', () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from '../../../contexts/AuthContext';

describe('ProtectedRoute', () => {
  it('redirects unauthenticated users to login', () => {
    vi.mocked(useAuth).mockReturnValue({
      user: null,
      loading: false,
      logout: vi.fn(),
      login: vi.fn(),
    });

    render(
      <MemoryRouter initialEntries={['/app']}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/app" element={<div>Private workspace</div>} />
          </Route>
          <Route path="/login" element={<div>GitHub login</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByText('GitHub login')).toBeInTheDocument();
  });

  it('renders protected content for an authenticated session', () => {
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: 1,
        login: 'octocat',
        name: 'The Octocat',
        avatar_url: null,
        html_url: 'https://github.com/octocat',
        bio: null,
      },
      loading: false,
      logout: vi.fn(),
      login: vi.fn(),
    });

    render(
      <MemoryRouter initialEntries={['/app']}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/app" element={<div>Private workspace</div>} />
          </Route>
          <Route path="/login" element={<div>GitHub login</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByText('Private workspace')).toBeInTheDocument();
  });
});
