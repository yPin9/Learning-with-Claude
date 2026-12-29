// 從 react-router-dom 拿連結元件，改名避免和自己的 Link 撞名。
import {
  Link as RouterLink, // 內部連結
  useLocation,
} from 'react-router-dom'

export function Nav() {
  const { pathname } = useLocation();
  return <RouterLink to="/rooms">{pathname}</RouterLink>;
}
