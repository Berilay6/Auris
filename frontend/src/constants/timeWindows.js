// Zaman aralığı seçenekleri. `id` yalnızca arayüzde kullanılır; backend'e
// `timeRange` gönderilir (startSimulation, getBaselineResult).
// Backend gece yarısına değen aralığı kabul etmez: `start` < `end` olmalı.
export const TIME_WINDOWS = [
  {
    id: 'peak_am',
    label: 'Peak Hour (07:00–09:00)',
    shortLabel: 'Peak Hour 07:00–09:00',
    timeRange: { start: '07:00', end: '09:00' },
  },
  {
    id: 'midday',
    label: 'Midday (11:00–13:00)',
    shortLabel: 'Midday 11:00–13:00',
    timeRange: { start: '11:00', end: '13:00' },
  },
  {
    id: 'peak_pm',
    label: 'Evening Peak (17:00–19:00)',
    shortLabel: 'Evening Peak 17:00–19:00',
    timeRange: { start: '17:00', end: '19:00' },
  },
  {
    id: 'night',
    label: 'Night (21:00–23:00)',
    shortLabel: 'Night 21:00–23:00',
    timeRange: { start: '21:00', end: '23:00' },
  },
];

export const DEFAULT_TIME_WINDOW_ID = 'peak_am';

export const getTimeWindow = (id) =>
  TIME_WINDOWS.find((w) => w.id === id) ?? TIME_WINDOWS[0];
