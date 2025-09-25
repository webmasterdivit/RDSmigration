"""
Lógica principal de migración de bases de datos
"""

import os
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import sqlparse
from tqdm import tqdm

from app.config import Config
from app.database.connection import DatabaseConnection, RDSManager
from app.utils.logger import MigrationLogger

logger = MigrationLogger(__name__)


class SQLFileMigrator:
    """Clase principal para migrar archivos SQL a RDS"""
    
    def __init__(self):
        self.db_connection = DatabaseConnection()
        self.rds_manager = RDSManager()
        self.sql_files_dir = Path(Config.SQL_FILES_DIR)
        self.stats = {
            'files_processed': 0,
            'files_success': 0,
            'files_failed': 0,
            'total_statements': 0,
            'total_time': 0.0,
            'errors': []
        }
    
    def discover_sql_files(self) -> List[Path]:
        """
        Descubre todos los archivos SQL en el directorio configurado
        
        Returns:
            Lista de rutas a archivos SQL
        """
        if not self.sql_files_dir.exists():
            logger.error(f"Directorio de archivos SQL no existe: {self.sql_files_dir}")
            return []
        
        sql_files = []
        for extension in ['*.sql', '*.SQL']:
            sql_files.extend(self.sql_files_dir.glob(extension))
        
        # Ordenar archivos por nombre para procesamiento consistente
        sql_files.sort()
        
        logger.info(f"Encontrados {len(sql_files)} archivos SQL")
        for file_path in sql_files:
            file_size = file_path.stat().st_size / (1024 * 1024)  # MB
            logger.info(f"  - {file_path.name} ({file_size:.2f} MB)")
        
        return sql_files
    
    def validate_sql_file(self, file_path: Path) -> Dict[str, Any]:
        """
        Valida un archivo SQL antes de la migración
        
        Args:
            file_path: Ruta al archivo SQL
            
        Returns:
            Diccionario con información de validación
        """
        validation_result = {
            'valid': False,
            'file_size_mb': 0.0,
            'statement_count': 0,
            'encoding': 'utf-8',
            'errors': []
        }
        
        try:
            # Verificar que el archivo existe y es legible
            if not file_path.exists():
                validation_result['errors'].append(f"Archivo no existe: {file_path}")
                return validation_result
            
            # Obtener tamaño del archivo
            file_size = file_path.stat().st_size
            validation_result['file_size_mb'] = file_size / (1024 * 1024)
            
            # Verificar tamaño máximo (500MB por defecto)
            max_size_mb = 500
            if validation_result['file_size_mb'] > max_size_mb:
                validation_result['errors'].append(
                    f"Archivo muy grande: {validation_result['file_size_mb']:.2f} MB "
                    f"(máximo: {max_size_mb} MB)"
                )
            
            # Leer y validar contenido
            try:
                content = file_path.read_text(encoding='utf-8')
                validation_result['encoding'] = 'utf-8'
            except UnicodeDecodeError:
                try:
                    content = file_path.read_text(encoding='latin-1')
                    validation_result['encoding'] = 'latin-1'
                    logger.warning(f"Archivo {file_path.name} usa codificación latin-1")
                except Exception as e:
                    validation_result['errors'].append(f"Error de codificación: {e}")
                    return validation_result
            
            # Validar sintaxis SQL básica
            try:
                parsed = sqlparse.parse(content)
                validation_result['statement_count'] = len([
                    stmt for stmt in parsed 
                    if stmt.ttype is None and str(stmt).strip()
                ])
            except Exception as e:
                validation_result['errors'].append(f"Error de sintaxis SQL: {e}")
                return validation_result
            
            # Verificar que no esté vacío
            if validation_result['statement_count'] == 0:
                validation_result['errors'].append("Archivo no contiene sentencias SQL válidas")
                return validation_result
            
            validation_result['valid'] = len(validation_result['errors']) == 0
            
        except Exception as e:
            validation_result['errors'].append(f"Error de validación: {e}")
        
        return validation_result
    
    def migrate_file(self, file_path: Path) -> Dict[str, Any]:
        """
        Migra un archivo SQL individual a RDS
        
        Args:
            file_path: Ruta al archivo SQL
            
        Returns:
            Resultado de la migración
        """
        start_time = time.time()
        result = {
            'success': False,
            'file_path': str(file_path),
            'statements_executed': 0,
            'duration': 0.0,
            'error': None
        }
        
        try:
            logger.info(f"🔍 PASO 1: Iniciando validación del archivo {file_path.name}")
            
            # Validar archivo
            validation = self.validate_sql_file(file_path)
            if not validation['valid']:
                result['error'] = f"Validación fallida: {', '.join(validation['errors'])}"
                logger.validation_result(False, result['error'])
                return result
            
            logger.validation_result(True, f"Archivo válido: {validation['statement_count']} sentencias")
            logger.file_processing(str(file_path), validation['file_size_mb'])
            
            logger.info(f"📖 PASO 2: Leyendo contenido del archivo ({validation['file_size_mb']:.2f} MB)")
            
            # Leer contenido del archivo
            content = file_path.read_text(encoding=validation['encoding'])
            
            logger.info(f"📄 Archivo leído exitosamente: {len(content)} caracteres")
            logger.info(f"🔗 PASO 3: Estableciendo conexión a la base de datos...")
            
            # Conectar a la base de datos
            if not self.db_connection.connect():
                result['error'] = "No se pudo establecer conexión a la base de datos"
                logger.error("❌ Fallo al conectar a la base de datos")
                return result
            
            logger.info("✅ Conexión establecida exitosamente")
            logger.info(f"🚀 PASO 4: Iniciando ejecución del script SQL...")
            
            # Ejecutar el script SQL
            logger.migration_start(str(file_path), f"{Config.RDS_ENDPOINT}/{Config.RDS_DATABASE}")
            
            with self.db_connection.transaction():
                logger.info("📝 Iniciando transacción...")
                statements_executed = self.db_connection.execute_script(content)
                logger.info(f"✅ Script ejecutado: {statements_executed} sentencias")
                result['statements_executed'] = statements_executed
            
            result['success'] = True
            result['duration'] = time.time() - start_time
            
            logger.migration_complete(
                str(file_path), 
                statements_executed, 
                result['duration']
            )
            
        except Exception as e:
            result['error'] = str(e)
            result['duration'] = time.time() - start_time
            logger.error(f"💥 ERROR EN MIGRACIÓN: {str(e)}")
            logger.migration_failed(str(file_path), str(e))
            
        finally:
            logger.info("🔌 Cerrando conexión a la base de datos...")
            self.db_connection.disconnect()
        
        return result
    
    def migrate_all_files(self) -> Dict[str, Any]:
        """
        Migra todos los archivos SQL encontrados
        
        Returns:
            Resumen de todas las migraciones
        """
        start_time = time.time()
        sql_files = self.discover_sql_files()
        
        if not sql_files:
            logger.error("No se encontraron archivos SQL para migrar")
            return self.stats
        
        logger.info(f"Iniciando migración de {len(sql_files)} archivos")
        
        # Procesar archivos con barra de progreso
        with tqdm(total=len(sql_files), desc="Migrando archivos", unit="archivo") as pbar:
            for file_path in sql_files:
                self.stats['files_processed'] += 1
                pbar.set_description(f"Migrando {file_path.name}")
                
                result = self.migrate_file(file_path)
                
                if result['success']:
                    self.stats['files_success'] += 1
                    self.stats['total_statements'] += result['statements_executed']
                else:
                    self.stats['files_failed'] += 1
                    self.stats['errors'].append({
                        'file': str(file_path),
                        'error': result['error']
                    })
                
                pbar.update(1)
                pbar.set_postfix({
                    'Exitosos': self.stats['files_success'],
                    'Fallidos': self.stats['files_failed']
                })
        
        self.stats['total_time'] = time.time() - start_time
        
        # Log resumen final
        logger.info("=" * 60)
        logger.info("RESUMEN DE MIGRACIÓN")
        logger.info("=" * 60)
        logger.info(f"Archivos procesados: {self.stats['files_processed']}")
        logger.info(f"Exitosos: {self.stats['files_success']}")
        logger.info(f"Fallidos: {self.stats['files_failed']}")
        logger.info(f"Total de sentencias ejecutadas: {self.stats['total_statements']}")
        logger.info(f"Tiempo total: {self.stats['total_time']:.2f} segundos")
        
        if self.stats['errors']:
            logger.error("ERRORES ENCONTRADOS:")
            for error in self.stats['errors']:
                logger.error(f"  - {error['file']}: {error['error']}")
        
        return self.stats
    
    def migrate_single_file(self, file_name: str) -> Dict[str, Any]:
        """
        Migra un archivo específico por nombre
        
        Args:
            file_name: Nombre del archivo SQL a migrar
            
        Returns:
            Resultado de la migración
        """
        file_path = self.sql_files_dir / file_name
        
        if not file_path.exists():
            # Buscar archivo con diferentes extensiones
            for ext in ['.sql', '.SQL']:
                test_path = self.sql_files_dir / f"{file_name}{ext}"
                if test_path.exists():
                    file_path = test_path
                    break
            else:
                error_msg = f"Archivo no encontrado: {file_name}"
                logger.error(error_msg)
                return {
                    'success': False,
                    'file_path': file_name,
                    'statements_executed': 0,
                    'duration': 0.0,
                    'error': error_msg
                }
        
        return self.migrate_file(file_path)
    
    def verify_migration(self) -> bool:
        """
        Verifica que la migración fue exitosa verificando conectividad y algunos datos
        
        Returns:
            True si la verificación es exitosa
        """
        try:
            if not self.db_connection.connect():
                logger.error("No se pudo conectar para verificación")
                return False
            
            # Ejecutar consultas básicas de verificación
            test_queries = [
                "SELECT 1 as test",
                "SHOW TABLES" if Config.RDS_ENGINE == 'mysql' else 
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'" if Config.RDS_ENGINE in ['postgresql', 'postgres'] else
                "SELECT name FROM sys.tables"
            ]
            
            for query in test_queries:
                try:
                    result = self.db_connection.execute_query(query)
                    logger.info(f"Consulta de verificación exitosa: {len(result) if result else 0} resultados")
                except Exception as e:
                    logger.warning(f"Consulta de verificación falló: {query} | Error: {e}")
            
            logger.info("✅ Verificación de migración completada")
            return True
            
        except Exception as e:
            logger.error(f"Error en verificación: {e}")
            return False
        finally:
            self.db_connection.disconnect()