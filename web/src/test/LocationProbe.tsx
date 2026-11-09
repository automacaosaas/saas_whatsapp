import { useLocation } from 'react-router-dom'

/** Mostra o endereço atual do roteador, para o teste conferir para onde o app foi. */
export function LocationProbe() {
  const location = useLocation()
  return <output data-testid="location">{location.pathname + location.search}</output>
}
