import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Navbar } from '../Navbar';

describe('Marketing Navbar', () => {
  it('omits Sign In on desktop and mobile while keeping Get Started active', () => {
    const onOpenModal = vi.fn();
    render(<Navbar onOpenModal={onOpenModal} />);

    expect(screen.queryByRole('button', { name: /Sign In/i })).not.toBeInTheDocument();

    const desktopGetStarted = screen.getByRole('button', { name: /Get Started/i });
    fireEvent.click(desktopGetStarted);
    expect(onOpenModal).toHaveBeenCalledWith('get-started');

    // Open mobile/tablet navigation drawer and check there is still no Sign In button
    fireEvent.click(screen.getByRole('button', { name: /Open menu/i }));
    expect(screen.queryByRole('button', { name: /Sign In/i })).not.toBeInTheDocument();

    const getStartedButtons = screen.getAllByRole('button', { name: /Get Started/i });
    expect(getStartedButtons).toHaveLength(2);
    fireEvent.click(getStartedButtons[1]);
    expect(onOpenModal).toHaveBeenLastCalledWith('get-started');
  });
});
