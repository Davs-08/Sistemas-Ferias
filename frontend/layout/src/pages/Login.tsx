import { useState } from "react"
import homeLogo from "../assets/Vertical.png"

type LoginProps = {
  onLogin: (matricula: string, senha: string) => Promise<void>
}

type FirstAccessPasswordProps = {
  matricula: string
  employeeName?: string
  onChangePassword: (novaSenha: string) => Promise<void>
  onBackToLogin: () => void
}

const Login = ({ onLogin }: LoginProps) => {
  const [matricula, setMatricula] = useState("")
  const [senha, setSenha] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsSubmitting(true)

    try {
      await onLogin(matricula, senha)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="login-shell">
      <section className="login-card">
        <img className="logo-login" src={homeLogo}></img>
        <p className="eyebrow">SISTEMA DE FERIAS - SEREC</p>
        <h2 className="section-title">Entrar</h2>


        <form className="form-grid login-form" onSubmit={handleSubmit}>
          <label className="full-span">
            <span>Matricula</span>
            <input
              type="text"
              value={matricula}
              onChange={(event) => setMatricula(event.target.value)}
              required
            />
          </label>

          <label className="full-span">
            <span>Senha</span>
            <input
              type="password"
              value={senha}
              onChange={(event) => setSenha(event.target.value)}
              required
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Entrando..." : "Entrar"}
          </button>
        </form>
      </section>
    </main>
  )
}

export const FirstAccessPassword = ({
  matricula,
  employeeName,
  onChangePassword,
  onBackToLogin,
}: FirstAccessPasswordProps) => {
  const [novaSenha, setNovaSenha] = useState("")
  const [confirmacao, setConfirmacao] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()

    if (novaSenha.length < 6) {
      window.alert("A nova senha deve ter pelo menos 6 caracteres.")
      return
    }

    if (novaSenha === matricula) {
      window.alert("A nova senha nao pode ser igual a matricula.")
      return
    }

    if (novaSenha !== confirmacao) {
      window.alert("As senhas informadas nao conferem.")
      return
    }

    setIsSubmitting(true)
    try {
      await onChangePassword(novaSenha)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="login-shell">
      <section className="login-card">
        <img className="logo-login" src={homeLogo}></img>
        <p className="eyebrow">PRIMEIRO ACESSO</p>
        <h2 className="section-title">Criar nova senha</h2>
        <p className="section-copy">
          {employeeName ? `${employeeName} - ${matricula}` : `Matricula ${matricula}`}
        </p>

        <form className="form-grid login-form" onSubmit={handleSubmit}>
          <label className="full-span">
            <span>Nova senha</span>
            <input
              type="password"
              value={novaSenha}
              onChange={(event) => setNovaSenha(event.target.value)}
              minLength={6}
              required
              autoFocus
            />
          </label>

          <label className="full-span">
            <span>Confirmar senha</span>
            <input
              type="password"
              value={confirmacao}
              onChange={(event) => setConfirmacao(event.target.value)}
              minLength={6}
              required
            />
          </label>

          <div className="action-row full-span login-actions">
            <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
              {isSubmitting ? "Salvando..." : "Salvar senha"}
            </button>
            <button type="button" className="btn btn-secondary" onClick={onBackToLogin}>
              Voltar
            </button>
          </div>
        </form>
      </section>
    </main>
  )
}

export default Login
