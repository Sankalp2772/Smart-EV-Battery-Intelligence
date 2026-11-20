import '@testing-library/jest-dom/vitest'

// Mock ResizeObserver for Recharts ResponsiveContainer in jsdom environment
class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

;(globalThis as unknown as { ResizeObserver: unknown }).ResizeObserver = MockResizeObserver
