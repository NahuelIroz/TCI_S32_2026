interface IncidenciaProps {
  maquina: string
  descripcion: string
  
}

function Incidencia({ maquina, descripcion }: IncidenciaProps) {
  return (
    <div className="incidencia">
      <h3>Maquina: {maquina}</h3>
      <p>Descripcion: {descripcion}</p>
    </div>
  )
}

export default Incidencia
