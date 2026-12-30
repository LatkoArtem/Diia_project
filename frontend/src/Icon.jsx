const PATHS = {
  check: 'M4.5 10.5 8.5 14.5 15.5 6',
  alert: 'M10 6.2v4.6M10 13.6v.2M10 2.8a7.2 7.2 0 1 0 0 14.4 7.2 7.2 0 0 0 0-14.4z',
  up: 'M10 16V4.5M5 9.5l5-5 5 5',
  down: 'M10 3.5v9.5M5.5 8.5l4.5 4.5 4.5-4.5M4 16.5h12',
}

export default function Icon({ name }) {
  return <svg className="icon" viewBox="0 0 20 20" aria-hidden="true"><path d={PATHS[name]} /></svg>
}
