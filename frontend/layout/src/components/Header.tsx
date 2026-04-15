import { Link, NavLink } from "react-router-dom"
import type { AuthUser } from "../data/vacationData"
import homeLogo from "../assets/Vertical.png"

type HeaderProps = {
  user: AuthUser | null
  onLogout: () => void
}

const Header = ({ user, onLogout }: HeaderProps) => {
  const navItems = [
    { to: "/", label: "Dashboard" },
    { to: "/funcionarios", label: "Funcionários" },
    ...(user?.permissions.canRequest ? [{ to: "/solicitacoes", label: "Aquisições" }] : []),
    ...(user?.permissions.canApprove ? [{ to: "/aprovacoes", label: "Aprovações" }] : []),
    ...(user?.permissions.canManageEmployees || user?.permissions.canManageUsers
      ? [{ to: "/administracao", label: "Cadastro" }]
      : []),
  ]

  return (
    <header className="topbar">
      <div className="topbar-brand">
        <Link to="/" className="home-button" aria-label="Ir para a tela inicial">
          <img src={homeLogo} alt="Home" className="home-button-image" />
        </Link>
        <div>
          <h1 className="topbar-title">Controle de Férias - SEREC</h1>
          {user ? (
            <p className="topbar-user">
              {user.name} - {user.roleName}
            </p>
          ) : null}
        </div>
      </div>

      <div className="topbar-actions">
        <nav className="topbar-nav" aria-label="Navegacao principal">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                isActive ? "nav-link nav-link-active" : "nav-link"
              }
            >
              {item.label}
            </NavLink>
          ))}
          <button type="button" className="btn btn-danger topbar-logout" onClick={onLogout}>
            Sair
          </button>
        </nav>
      </div>
    </header>
  )
}

export default Header
