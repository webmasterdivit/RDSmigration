"""
Sistema de logging para RDS Migration Tool
"""

import logging
import logging.config
import os
from typing import Optional

from app.config import LOGGING_CONFIG, Config


def setup_logging(log_level: Optional[str] = None) -> None:
    """
    Configura el sistema de logging de la aplicación
    
    Args:
        log_level: Nivel de logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # Crear directorio de logs si no existe
    os.makedirs(Config.LOGS_DIR, exist_ok=True)
    
    # Usar el nivel especificado o el de la configuración
    if log_level:
        LOGGING_CONFIG['handlers']['console']['level'] = log_level.upper()
    
    # Aplicar configuración
    logging.config.dictConfig(LOGGING_CONFIG)


def get_logger(name: str) -> logging.Logger:
    """
    Obtiene un logger configurado para el módulo especificado
    
    Args:
        name: Nombre del módulo
        
    Returns:
        Logger configurado
    """
    return logging.getLogger(name)


class MigrationLogger:
    """Clase helper para logging específico de migración"""
    
    def __init__(self, name: str):
        self.logger = get_logger(name)
    
    def info(self, message: str, **kwargs) -> None:
        """Log de información"""
        self.logger.info(message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> None:
        """Log de advertencia"""
        self.logger.warning(message, **kwargs)
    
    def error(self, message: str, **kwargs) -> None:
        """Log de error"""
        self.logger.error(message, **kwargs)
    
    def debug(self, message: str, **kwargs) -> None:
        """Log de debug"""
        self.logger.debug(message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> None:
        """Log crítico"""
        self.logger.critical(message, **kwargs)
    
    def migration_start(self, file_path: str, target_db: str) -> None:
        """Log de inicio de migración"""
        self.info(f"🚀 Iniciando migración: {file_path} -> {target_db}")
    
    def migration_complete(self, file_path: str, records_processed: int, duration: float) -> None:
        """Log de migración completada"""
        self.info(f"✅ Migración completada: {file_path} | "
                 f"Registros: {records_processed} | "
                 f"Duración: {duration:.2f}s")
    
    def migration_failed(self, file_path: str, error: str) -> None:
        """Log de migración fallida"""
        self.error(f"❌ Migración fallida: {file_path} | Error: {error}")
    
    def connection_established(self, endpoint: str, database: str) -> None:
        """Log de conexión establecida"""
        self.info(f"🔗 Conexión establecida: {endpoint}/{database}")
    
    def connection_failed(self, endpoint: str, error: str) -> None:
        """Log de fallo de conexión"""
        self.error(f"🚫 Fallo de conexión: {endpoint} | Error: {error}")
    
    def file_processing(self, file_path: str, size_mb: float) -> None:
        """Log de procesamiento de archivo"""
        self.info(f"📁 Procesando archivo: {file_path} ({size_mb:.2f} MB)")
    
    def batch_processed(self, batch_num: int, batch_size: int, total_batches: int) -> None:
        """Log de lote procesado"""
        progress = (batch_num / total_batches) * 100
        self.info(f"📊 Lote {batch_num}/{total_batches} procesado "
                 f"({batch_size} registros) - {progress:.1f}% completado")
    
    def retry_attempt(self, attempt: int, max_attempts: int, error: str) -> None:
        """Log de intento de reintento"""
        self.warning(f"🔄 Reintento {attempt}/{max_attempts} | Error: {error}")
    
    def validation_result(self, passed: bool, message: str) -> None:
        """Log de resultado de validación"""
        if passed:
            self.info(f"✅ Validación exitosa: {message}")
        else:
            self.error(f"❌ Validación fallida: {message}")


# Logger global para la aplicación
app_logger = MigrationLogger('rds_migration')