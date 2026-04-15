import { useState } from "react"

type LoginProps = {
  onLogin: (matricula: string, senha: string) => Promise<void>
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
        <p className="eyebrow">Acesso ao Sistema</p>
        <h2 className="section-title">Entrar com matrícula e senha</h2>
        <p className="section-copy">
          Acesso restrito para gerentes, diretoria e secretaria executiva cadastrados.
        </p>

        <form className="form-grid login-form" onSubmit={handleSubmit}>
          <label className="full-span">
            <span>Matrícula</span>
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

export default Login
