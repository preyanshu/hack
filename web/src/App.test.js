import { render, screen } from '@testing-library/react';
import App from './App';

test('renders topology visualizer heading', () => {
  render(<App />);
  expect(screen.getByText(/topology visualizer/i)).toBeInTheDocument();
});
