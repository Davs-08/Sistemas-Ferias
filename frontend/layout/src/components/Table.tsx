interface Props {
  headers: string[]
  data: any[]
}

const Table = ({ headers, data }: Props) => {
  return (
    <table className="w-full border mt-4">
      <thead className="bg-gray-200">
        <tr>
          {headers.map((h, i) => (
            <th key={i} className="p-2">{h}</th>
          ))}
        </tr>
      </thead>

      <tbody>
        {data.map((row, i) => (
          <tr key={i} className="text-center">
            {Object.values(row).map((value, j) => (
              <td key={j} className="p-2 border">
                {value as string}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default Table