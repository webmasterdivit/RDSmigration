"""
Manejo de conexiones a bases de datos para RDS Migration Tool
"""

import time
from contextlib import contextmanager
from typing import Optional, Dict, Any, Generator
import pymysql
import psycopg2
import pyodbc
import boto3
from botocore.exceptions import ClientError

from app.config import Config
from app.utils.logger import MigrationLogger

logger = MigrationLogger(__name__)


class DatabaseConnection:
    """Clase para manejar conexiones a diferentes tipos de bases de datos"""
    
    def __init__(self):
        self.connection = None
        self.engine = Config.RDS_ENGINE
        self.config = self._get_connection_config()
    
    def _get_connection_config(self) -> Dict[str, Any]:
        """Obtiene la configuración de conexión según el engine"""
        base_config = {
            'host': Config.RDS_ENDPOINT,
            'port': Config.RDS_PORT,
            'database': Config.RDS_DATABASE,
            'user': Config.RDS_USERNAME,
            'password': Config.RDS_PASSWORD,
        }
        
        # Configuraciones específicas por engine
        if self.engine == 'mysql':
            base_config.update({
                'charset': 'utf8mb4',
                'autocommit': False,
                'connect_timeout': 60,
                'read_timeout': 300,
                'write_timeout': 300,
            })
            if Config.RDS_SSL_CA:
                base_config['ssl_ca'] = Config.RDS_SSL_CA
                base_config['ssl_verify_cert'] = Config.RDS_SSL_VERIFY
                
        elif self.engine in ['postgresql', 'postgres']:
            base_config.update({
                'sslmode': 'require' if Config.RDS_SSL_VERIFY else 'prefer',
                'connect_timeout': 60,
                'application_name': 'rds_migration_tool',
            })
            if Config.RDS_SSL_CA:
                base_config['sslrootcert'] = Config.RDS_SSL_CA
                
        elif self.engine in ['sqlserver', 'mssql']:
            # Para SQL Server usamos una cadena de conexión diferente
            driver = 'ODBC Driver 18 for SQL Server'
            base_config = {
                'driver': driver,
                'server': f"{Config.RDS_ENDPOINT},{Config.RDS_PORT}",
                'database': Config.RDS_DATABASE,
                'uid': Config.RDS_USERNAME,
                'pwd': Config.RDS_PASSWORD,
                'timeout': 60,
                'encrypt': 'yes' if Config.RDS_SSL_VERIFY else 'no',
                'trustservercertificate': 'no' if Config.RDS_SSL_VERIFY else 'yes',
            }
        
        return base_config
    
    def connect(self) -> bool:
        """
        Establece conexión a la base de datos
        
        Returns:
            True si la conexión fue exitosa, False en caso contrario
        """
        try:
            if self.engine == 'mysql':
                self.connection = pymysql.connect(**self.config)
                
            elif self.engine in ['postgresql', 'postgres']:
                self.connection = psycopg2.connect(**self.config)
                
            elif self.engine in ['sqlserver', 'mssql']:
                # Construir cadena de conexión para SQL Server
                conn_str = ';'.join([f"{k}={v}" for k, v in self.config.items()])
                self.connection = pyodbc.connect(conn_str)
            
            # Verificar conexión
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            
            logger.connection_established(Config.RDS_ENDPOINT, Config.RDS_DATABASE)
            return True
            
        except Exception as e:
            logger.connection_failed(Config.RDS_ENDPOINT, str(e))
            return False
    
    def disconnect(self) -> None:
        """Cierra la conexión a la base de datos"""
        if self.connection:
            try:
                self.connection.close()
                logger.info("Conexión cerrada exitosamente")
            except Exception as e:
                logger.error(f"Error al cerrar conexión: {e}")
            finally:
                self.connection = None
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> Optional[list]:
        """
        Ejecuta una consulta SQL
        
        Args:
            query: Consulta SQL a ejecutar
            params: Parámetros para la consulta
            
        Returns:
            Resultados de la consulta o None si es una operación sin retorno
        """
        if not self.connection:
            raise ConnectionError("No hay conexión establecida")
        
        cursor = self.connection.cursor()
        try:
            cursor.execute(query, params or ())
            
            # Si es una consulta SELECT, retornar resultados
            if query.strip().upper().startswith('SELECT'):
                return cursor.fetchall()
            else:
                # Para operaciones DML/DDL, hacer commit
                self.connection.commit()
                return None
                
        except Exception as e:
            self.connection.rollback()
            raise e
        finally:
            cursor.close()
    
    def execute_script(self, script: str) -> int:
        """
        Ejecuta un script SQL completo
        
        Args:
            script: Script SQL a ejecutar
            
        Returns:
            Número de sentencias ejecutadas exitosamente
        """
        if not self.connection:
            raise ConnectionError("No hay conexión establecida")
        
        # Dividir el script en sentencias individuales
        statements = self._split_sql_script(script)
        executed_count = 0
        
        cursor = self.connection.cursor()
        try:
            for i, statement in enumerate(statements):
                statement = statement.strip()
                if not statement or statement.startswith('--'):
                    continue
                
                try:
                    cursor.execute(statement)
                    executed_count += 1
                    
                    # Log progreso cada 100 sentencias
                    if executed_count % 100 == 0:
                        logger.info(f"Ejecutadas {executed_count}/{len(statements)} sentencias")
                        
                except Exception as e:
                    logger.error(f"Error en sentencia {i+1}: {statement[:100]}... | Error: {e}")
                    raise e
            
            self.connection.commit()
            logger.info(f"Script ejecutado exitosamente: {executed_count} sentencias")
            return executed_count
            
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Error ejecutando script: {e}")
            raise e
        finally:
            cursor.close()
    
    def _split_sql_script(self, script: str) -> list[str]:
        """
        Divide un script SQL en sentencias individuales
        
        Args:
            script: Script SQL completo
            
        Returns:
            Lista de sentencias SQL individuales
        """
        # Remover comentarios de línea
        lines = []
        for line in script.split('\n'):
            line = line.strip()
            if line and not line.startswith('--'):
                lines.append(line)
        
        # Unir líneas y dividir por punto y coma
        full_script = ' '.join(lines)
        statements = [stmt.strip() for stmt in full_script.split(';') if stmt.strip()]
        
        return statements
    
    @contextmanager
    def transaction(self) -> Generator[None, None, None]:
        """
        Context manager para transacciones
        """
        if not self.connection:
            raise ConnectionError("No hay conexión establecida")
        
        try:
            yield
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise


class RDSManager:
    """Clase para operaciones específicas de AWS RDS"""
    
    def __init__(self):
        self.rds_client = boto3.client(
            'rds',
            aws_access_key_id=Config.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=Config.AWS_SECRET_ACCESS_KEY,
            region_name=Config.AWS_REGION
        )
    
    def verify_rds_instance(self, db_instance_identifier: str) -> Dict[str, Any]:
        """
        Verifica que la instancia RDS existe y está disponible
        
        Args:
            db_instance_identifier: Identificador de la instancia RDS
            
        Returns:
            Información de la instancia RDS
        """
        try:
            response = self.rds_client.describe_db_instances(
                DBInstanceIdentifier=db_instance_identifier
            )
            
            instance = response['DBInstances'][0]
            status = instance['DBInstanceStatus']
            
            if status != 'available':
                raise RuntimeError(f"La instancia RDS no está disponible. Estado: {status}")
            
            logger.info(f"Instancia RDS verificada: {db_instance_identifier} ({status})")
            return instance
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'DBInstanceNotFoundFault':
                raise RuntimeError(f"Instancia RDS no encontrada: {db_instance_identifier}")
            else:
                raise RuntimeError(f"Error verificando instancia RDS: {e}")
    
    def get_connection_info(self, db_instance_identifier: str) -> Dict[str, Any]:
        """
        Obtiene información de conexión de la instancia RDS
        
        Args:
            db_instance_identifier: Identificador de la instancia RDS
            
        Returns:
            Información de conexión
        """
        instance = self.verify_rds_instance(db_instance_identifier)
        
        return {
            'endpoint': instance['Endpoint']['Address'],
            'port': instance['Endpoint']['Port'],
            'engine': instance['Engine'],
            'engine_version': instance['EngineVersion'],
            'database_name': instance.get('DBName', ''),
            'master_username': instance['MasterUsername'],
            'availability_zone': instance['AvailabilityZone'],
            'storage_encrypted': instance['StorageEncrypted'],
        }


def test_connection() -> bool:
    """
    Prueba la conexión a la base de datos RDS
    
    Returns:
        True si la conexión es exitosa, False en caso contrario
    """
    db_conn = DatabaseConnection()
    
    for attempt in range(Config.MAX_RETRIES + 1):
        if db_conn.connect():
            db_conn.disconnect()
            return True
        
        if attempt < Config.MAX_RETRIES:
            logger.retry_attempt(attempt + 1, Config.MAX_RETRIES, "Fallo de conexión")
            time.sleep(Config.RETRY_DELAY)
    
    return False