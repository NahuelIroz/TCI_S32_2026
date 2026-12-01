from sqlmodel import Session
from app.models.scanner import ScannerResultado, TipoEntidadQR
from app.repositories.scanner_repository import ScannerRepository
from app.services.repuesto_service import RepuestoService


class ScannerService:

    def __init__(self):
        self.repository = ScannerRepository()
        self.repuesto_service = RepuestoService()

    def resolver_codigo(
        self,
        session: Session,
        codigo: str,
    ) -> ScannerResultado:
        codigo_limpio = codigo.strip()

        repuesto = self.repository.buscar_repuesto(session, codigo_limpio)
        if repuesto:
            reservado = self.repuesto_service.reserva_repository.sumar_reservado_activo(
                session, repuesto.id
            )
            repuesto_dto = self.repuesto_service.convertir_respuesta(repuesto, reservado)
            return ScannerResultado(
                codigo=codigo_limpio,
                encontrado=True,
                tipo=TipoEntidadQR.REPUESTO,
                mensaje="Repuesto identificado correctamente",
                repuesto=repuesto_dto,
            )

        maquina = self.repository.buscar_maquina(session, codigo_limpio)
        if maquina:
            return ScannerResultado(
                codigo=codigo_limpio,
                encontrado=True,
                tipo=TipoEntidadQR.MAQUINA,
                mensaje="Máquina identificada correctamente",
                maquina=maquina,
            )

        return ScannerResultado(
            codigo=codigo_limpio,
            encontrado=False,
            tipo=TipoEntidadQR.DESCONOCIDO,
            mensaje=f"No se encontró ningún repuesto ni máquina con el código '{codigo_limpio}'",
        )
