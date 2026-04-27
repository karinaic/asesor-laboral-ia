"""
Rate Limiting — Control de acceso por sesion.
Previene abuso del servicio, DoS economico y scraping sistematico.
"""
import time
import hashlib
from collections import defaultdict
from datetime import datetime


class RateLimiter:
    """
    Limita el numero de consultas por sesion/IP en ventanas de tiempo.
    Implementa token bucket algorithm — sencillo y efectivo.
    """

    def __init__(self):
        # Almacena historial de consultas por session_id
        self.historial = defaultdict(list)

        # Limites configurables
        self.LIMITE_POR_MINUTO = 10      # max consultas por minuto
        self.LIMITE_POR_HORA = 50        # max consultas por hora
        self.LIMITE_POR_DIA = 200        # max consultas por dia
        self.MAX_LONGITUD_CONSULTA = 1000 # max caracteres por consulta

    def generar_session_id(self, identificador: str) -> str:
        """Genera un ID de sesion anonimo no reversible."""
        return hashlib.sha256(identificador.encode()).hexdigest()[:16]

    def limpiar_historial_antiguo(self, session_id: str):
        """Elimina entradas antiguas para liberar memoria."""
        ahora = time.time()
        self.historial[session_id] = [
            t for t in self.historial[session_id]
            if ahora - t < 86400  # mantiene solo ultimas 24h
        ]

    def verificar_limite(self, session_id: str, consulta: str = "") -> dict:
        """
        Verifica si la sesion puede hacer una consulta mas.
        Retorna dict con permitido, motivo y tiempo de espera.
        """
        ahora = time.time()
        self.limpiar_historial_antiguo(session_id)
        timestamps = self.historial[session_id]

        # Verifica longitud de consulta
        if len(consulta) > self.MAX_LONGITUD_CONSULTA:
            return {
                "permitido": False,
                "motivo": "consulta_demasiado_larga",
                "mensaje": (
                    f"Tu consulta supera el limite de "
                    f"{self.MAX_LONGITUD_CONSULTA} caracteres. "
                    f"Por favor, reformulala de forma mas concisa."
                ),
                "espera_segundos": 0
            }

        # Verifica limite por minuto
        consultas_ultimo_minuto = sum(
            1 for t in timestamps if ahora - t < 60
        )
        if consultas_ultimo_minuto >= self.LIMITE_POR_MINUTO:
            espera = 60 - (ahora - min(
                t for t in timestamps if ahora - t < 60
            ))
            return {
                "permitido": False,
                "motivo": "limite_por_minuto",
                "mensaje": (
                    f"Has realizado demasiadas consultas en poco tiempo. "
                    f"Por favor, espera {int(espera)} segundos."
                ),
                "espera_segundos": int(espera)
            }

        # Verifica limite por hora
        consultas_ultima_hora = sum(
            1 for t in timestamps if ahora - t < 3600
        )
        if consultas_ultima_hora >= self.LIMITE_POR_HORA:
            return {
                "permitido": False,
                "motivo": "limite_por_hora",
                "mensaje": (
                    f"Has alcanzado el limite de {self.LIMITE_POR_HORA} "
                    f"consultas por hora. Vuelve en unos minutos."
                ),
                "espera_segundos": 300
            }

        # Verifica limite por dia
        consultas_hoy = len(timestamps)
        if consultas_hoy >= self.LIMITE_POR_DIA:
            return {
                "permitido": False,
                "motivo": "limite_por_dia",
                "mensaje": (
                    f"Has alcanzado el limite diario de "
                    f"{self.LIMITE_POR_DIA} consultas. "
                    f"Vuelve manana."
                ),
                "espera_segundos": 3600
            }

        # Todo OK — registra la consulta
        self.historial[session_id].append(ahora)
        return {
            "permitido": True,
            "motivo": None,
            "mensaje": None,
            "consultas_restantes_minuto": self.LIMITE_POR_MINUTO - consultas_ultimo_minuto - 1,
            "consultas_restantes_hora": self.LIMITE_POR_HORA - consultas_ultima_hora - 1
        }

    def obtener_estadisticas(self, session_id: str) -> dict:
        """Estadisticas de uso de una sesion."""
        ahora = time.time()
        self.limpiar_historial_antiguo(session_id)
        timestamps = self.historial[session_id]

        return {
            "session_id": session_id,
            "consultas_ultimo_minuto": sum(1 for t in timestamps if ahora - t < 60),
            "consultas_ultima_hora": sum(1 for t in timestamps if ahora - t < 3600),
            "consultas_hoy": len(timestamps),
            "limites": {
                "por_minuto": self.LIMITE_POR_MINUTO,
                "por_hora": self.LIMITE_POR_HORA,
                "por_dia": self.LIMITE_POR_DIA
            }
        }


# Instancia global del rate limiter
rate_limiter = RateLimiter()