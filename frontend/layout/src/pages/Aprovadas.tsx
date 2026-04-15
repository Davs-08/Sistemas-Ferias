import { useEffect, useState } from "react"
import { api } from "../../services/api"

const Aprovadas = () => {
  const [dados, setDados] = useState<any[]>([])

  useEffect(() => {
    api.get("/aprovadas")
      .then(res => setDados(res.data))
  }, [])

  return (
    <div className="p-6">
      <h1 className="text-xl font-bold mb-4">Férias Aprovadas</h1>

      <table className="w-full border">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Início</th>
            <th>Dias</th>
          </tr>
        </thead>

        <tbody>
          {dados.map((item) => (
            <tr key={item.id}>
              <td>{item.nome}</td>
              <td>{item.inicio}</td>
              <td>{item.dias}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default Aprovadas