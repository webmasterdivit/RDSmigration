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
            logger.info(f"🔌 Intentando conectar a {self.engine} en {Config.RDS_ENDPOINT}:{Config.RDS_PORT}")
            
            if self.engine == 'mysql':
                logger.info("🐬 Conectando a MySQL...")
                self.connection = pymysql.connect(**self.config)
                
            elif self.engine in ['postgresql', 'postgres']:
                logger.info("🐘 Conectando a PostgreSQL...")
                self.connection = psycopg2.connect(**self.config)
                
            elif self.engine in ['sqlserver', 'mssql']:
                logger.info("🏢 Conectando a SQL Server...")
                # Construir cadena de conexión para SQL Server
                conn_str = ';'.join([f"{k}={v}" for k, v in self.config.items()])
                self.connection = pyodbc.connect(conn_str)
            
            logger.info("✅ Conexión establecida, verificando...")
            
            # Verificar conexión con timeout
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1 as test_connection")
            result = cursor.fetchone()
            cursor.close()
            
            logger.info(f"🎯 Verificación exitosa: {result}")
            logger.connection_established(Config.RDS_ENDPOINT, Config.RDS_DATABASE)
            return True
            
        except Exception as e:
            logger.error(f"💥 Error detallado de conexión: {type(e).__name__}: {e}")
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
        
        logger.info(f"🔍 Analizando script SQL de {len(script)} caracteres...")
        
        # Dividir el script en sentencias individuales
        statements = self._split_sql_script(script)
        executed_count = 0
        
        logger.info(f"📊 Script dividido en {len(statements)} sentencias")
        
        if len(statements) == 0:
            logger.warning("⚠️  No se encontraron sentencias SQL válidas en el archivo")
            return 0
        
        cursor = self.connection.cursor()
        try:
            logger.info(f"🚀 Iniciando ejecución de {len(statements)} sentencias...")
            
            for i, statement in enumerate(statements):
                statement = statement.strip()
                if not statement or statement.startswith('--'):
                    logger.debug(f"Saltando sentencia vacía o comentario en línea {i+1}")
                    continue
                
                try:
                    logger.debug(f"▶️  Ejecutando sentencia {i+1}/{len(statements)}: {statement[:50]}...")
                    cursor.execute(statement)
                    executed_count += 1
                    
                    # Log progreso cada 50 sentencias para archivos grandes
                    if executed_count % 50 == 0:
                        progress = (executed_count / len(statements)) * 100
                        logger.info(f"📈 Progreso: {executed_count}/{len(statements)} sentencias ({progress:.1f}%)")
                        
                    # Log progreso cada 1000 sentencias
                    if executed_count % 1000 == 0:
                        logger.info(f"✅ Ejecutadas {executed_count}/{len(statements)} sentencias")
                        
                except Exception as e:
                    logger.error(f"💥 Error en sentencia {i+1}/{len(statements)}")
                    logger.error(f"📝 Sentencia: {statement[:200]}...")
                    logger.error(f"🚨 Error: {e}")
                    
                    # Para procedimientos o funciones problemáticas, continuar con el resto
                    if any(keyword in statement.upper() for keyword in ['CREATE DEFINER', 'CREATE PROCEDURE', 'CREATE FUNCTION']):
                        logger.warning(f"⚠️  Saltando procedimiento/función problemática (sentencia {i+1})")
                        continue
                    else:
                        # Para otros errores, fallar completamente
                        raise e
            
            logger.info("💾 Haciendo commit de la transacción...")
            self.connection.commit()
            logger.info(f"✅ Script ejecutado exitosamente: {executed_count} sentencias")
            return executed_count
            
        except Exception as e:
            logger.error("🔄 Haciendo rollback debido a error...")
            self.connection.rollback()
            logger.error(f"💥 Error ejecutando script: {e}")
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
        logger.info("🔧 Dividiendo script SQL en sentencias individuales...")
        
        # Primero, limpiar problemas comunes de dumps MySQL
        script = self._clean_mysql_dump(script)
        
        # Remover comentarios de línea y procesar línea por línea
        lines = []
        comment_count = 0
        empty_count = 0
        
        for line_num, line in enumerate(script.split('\n'), 1):
            line = line.strip()
            if not line:
                empty_count += 1
                continue
            if line.startswith('--'):
                comment_count += 1
                continue
            lines.append(line)
        
        logger.info(f"📋 Procesadas {line_num} líneas: {len(lines)} válidas, {comment_count} comentarios, {empty_count} vacías")
        
        # Unir líneas y dividir por punto y coma
        full_script = ' '.join(lines)
        logger.info(f"📝 Script unificado: {len(full_script)} caracteres")
        
        # Dividir por punto y coma, pero ser más cuidadoso
        raw_statements = full_script.split(';')
        statements = []
        
        for i, stmt in enumerate(raw_statements):
            stmt = stmt.strip()
            if stmt and not self._is_client_only_command(stmt):
                statements.append(stmt)
                if i < 5:  # Log las primeras 5 sentencias para debug
                    logger.debug(f"Sentencia {i+1}: {stmt[:100]}...")
        
        logger.info(f"✅ Script dividido en {len(statements)} sentencias válidas")
        
        if len(statements) > 0:
            logger.info(f"🔍 Primera sentencia: {statements[0][:100]}...")
            logger.info(f"🔍 Última sentencia: {statements[-1][:100]}...")
        
        return statements
    
    def _clean_mysql_dump(self, script: str) -> str:
        """
        Limpia un dump de MySQL para hacerlo compatible con ejecución programática
        
        Args:
            script: Script SQL original
            
        Returns:
            Script limpio
        """
        logger.info("🧹 Limpiando dump MySQL...")
        
        import re
        
        # Contador de reemplazos
        delimiter_count = 0
        procedure_count = 0
        removed_procedures = 0
        
        # Paso 1: Remover procedimientos almacenados problemáticos temporalmente
        # (Pueden ser agregados manualmente después si son necesarios)
        procedure_patterns = [
            r'DELIMITER\s+\$\$.*?CREATE\s+DEFINER.*?PROCEDURE.*?\$\$\s*DELIMITER\s*;',
            r'DELIMITER\s+\$\$.*?CREATE\s+DEFINER.*?FUNCTION.*?\$\$\s*DELIMITER\s*;',
            r'DELIMITER\s+\$\$.*?CREATE.*?TRIGGER.*?\$\$\s*DELIMITER\s*;',
            r'CREATE\s+DEFINER.*?PROCEDURE.*?END\s*;',
            r'CREATE\s+DEFINER.*?FUNCTION.*?END\s*;',
        ]
        
        cleaned_script = script
        
        for pattern in procedure_patterns:
            matches = re.findall(pattern, cleaned_script, flags=re.DOTALL | re.IGNORECASE)
            if matches:
                removed_procedures += len(matches)
                logger.warning(f"⚠️  Removiendo {len(matches)} procedimientos/funciones (no compatibles con migración automática)")
                cleaned_script = re.sub(pattern, '', cleaned_script, flags=re.DOTALL | re.IGNORECASE)
        
        # Paso 2: Limpiar comandos DELIMITER restantes
        cleaned_script = re.sub(r'DELIMITER\s+\$\$\s*', '', cleaned_script)
        cleaned_script = re.sub(r'DELIMITER\s*;\s*', '', cleaned_script)
        cleaned_script = re.sub(r'\$\$', ';', cleaned_script)
        
        # Paso 3: Limpiar DROP PROCEDURE IF EXISTS que pueden haber quedado huérfanos
        cleaned_script = re.sub(r'DROP\s+PROCEDURE\s+IF\s+EXISTS\s+[^;]+;', '', cleaned_script, flags=re.IGNORECASE)
        cleaned_script = re.sub(r'DROP\s+FUNCTION\s+IF\s+EXISTS\s+[^;]+;', '', cleaned_script, flags=re.IGNORECASE)
        
        # Paso 4: Limpiar entidades HTML problemáticas en los datos
        html_entities = {
            '&iacute': 'í',
            '&aacute': 'á',
            '&eacute': 'é',
            '&oacute': 'ó',
            '&uacute': 'ú',
            '&ntilde': 'ñ',
            '&Iacute': 'Í',
            '&Aacute': 'Á',
            '&Eacute': 'É',
            '&Oacute': 'Ó',
            '&Uacute': 'Ú',
            '&Ntilde': 'Ñ',
            '&quot': '"',
            '&amp': '&',
            '&lt': '<',
            '&gt': '>',
        }
        
        entities_replaced = 0
        for entity, replacement in html_entities.items():
            if entity in cleaned_script:
                cleaned_script = cleaned_script.replace(entity, replacement)
                entities_replaced += 1
        
        if entities_replaced > 0:
            logger.info(f"🔧 Limpiadas {entities_replaced} tipos de entidades HTML")
        
        # Paso 5: Limpiar líneas vacías múltiples
        cleaned_script = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned_script)
        
        if removed_procedures > 0:
            logger.warning(f"🚫 Removidos {removed_procedures} procedimientos/funciones almacenados")
            logger.info("💡 Sugerencia: Crea los procedimientos manualmente después de la migración")
        
        logger.info("✅ Limpieza de dump MySQL completada")
        
        return cleaned_script
    
    def _is_client_only_command(self, statement: str) -> bool:
        """
        Verifica si una sentencia es específica del cliente MySQL y debe ser ignorada
        
        Args:
            statement: Sentencia SQL
            
        Returns:
            True si debe ser ignorada
        """
        statement_upper = statement.upper().strip()
        
        client_only_commands = [
            'DELIMITER',
            '/*',
            '*/',
        ]
        
        for cmd in client_only_commands:
            if statement_upper.startswith(cmd):
                logger.debug(f"Ignorando comando específico del cliente: {statement[:50]}...")
                return True
        
        return False
    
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