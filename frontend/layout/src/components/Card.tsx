interface Props {
  titulo: string
  valor: string | number
}

const Card = ({ titulo, valor }: Props) => {
  return (
    <div className="bg-white shadow rounded p-4 w-full">
      <h3 className="text-gray-500">{titulo}</h3>
      <p className="text-2xl font-bold">{valor}</p>
    </div>
  )
}

export default Card