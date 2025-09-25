"""
Configuración de la aplicación RDS Migration Tool
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()


class Config:
    """Configuración principal de la aplicación"""
    
    # AWS Configuration
    AWS_ACCESS_KEY_ID: str = os.getenv('AWS_ACCESS_KEY_ID', '')
    AWS_SECRET_ACCESS_KEY: str = os.getenv('AWS_SECRET_ACCESS_KEY', '')
    AWS_REGION: str = os.getenv('AWS_REGION', 'us-east-1')
    
    # RDS Configuration
    RDS_ENDPOINT: str = os.getenv('RDS_ENDPOINT', '')
    RDS_PORT: int = int(os.getenv('RDS_PORT', '3306'))
    RDS_DATABASE: str = os.getenv('RDS_DATABASE', '')
    RDS_USERNAME: str = os.getenv('RDS_USERNAME', '')
    RDS_PASSWORD: str = os.getenv('RDS_PASSWORD', '')
    RDS_ENGINE: str = os.getenv('RDS_ENGINE', 'mysql').lower()
    
    # SSL Configuration
    RDS_SSL_CA: Optional[str] = os.getenv('RDS_SSL_CA')
    RDS_SSL_VERIFY: bool = os.getenv('RDS_SSL_VERIFY', 'true').lower() == 'true'
    
    # Application Configuration
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO').upper()
    BATCH_SIZE: int = int(os.getenv('BATCH_SIZE', '1000'))
    MAX_RETRIES: int = int(os.getenv('MAX_RETRIES', '3'))
    RETRY_DELAY: int = int(os.getenv('RETRY_DELAY', '5'))  # segundos
    
    # Paths
    SQL_FILES_DIR: str = os.getenv('SQL_FILES_DIR', '/app/sql_files')
    LOGS_DIR: str = os.getenv('LOGS_DIR', '/app/logs')
    
    # Database Engine Configurations
    ENGINE_PORTS = {
        'mysql': 3306,
        'postgresql': 5432,
        'postgres': 5432,
        'sqlserver': 1433,
        'mssql': 1433
    }
    
    @classmethod
    def validate(cls) -> list[str]:
        """Valida la configuración y retorna lista de errores"""
        errors = []
        
        # Validar configuración AWS (opcional para funciones básicas)
        # if not cls.AWS_ACCESS_KEY_ID:
        #     errors.append("AWS_ACCESS_KEY_ID es requerido")
        # if not cls.AWS_SECRET_ACCESS_KEY:
        #     errors.append("AWS_SECRET_ACCESS_KEY es requerido")
            
        # Validar configuración RDS
        if not cls.RDS_ENDPOINT:
            errors.append("RDS_ENDPOINT es requerido")
        if not cls.RDS_DATABASE:
            errors.append("RDS_DATABASE es requerido")
        if not cls.RDS_USERNAME:
            errors.append("RDS_USERNAME es requerido")
        if not cls.RDS_PASSWORD:
            errors.append("RDS_PASSWORD es requerido")
            
        # Validar engine
        if cls.RDS_ENGINE not in cls.ENGINE_PORTS:
            errors.append(f"RDS_ENGINE debe ser uno de: {', '.join(cls.ENGINE_PORTS.keys())}")
            
        # Validar rangos numéricos
        if cls.BATCH_SIZE <= 0:
            errors.append("BATCH_SIZE debe ser mayor a 0")
        if cls.MAX_RETRIES < 0:
            errors.append("MAX_RETRIES debe ser mayor o igual a 0")
            
        return errors
    
    @classmethod
    def get_connection_string(cls) -> str:
        """Genera string de conexión según el engine"""
        if cls.RDS_ENGINE in ['mysql']:
            return f"mysql+pymysql://{cls.RDS_USERNAME}:{cls.RDS_PASSWORD}@{cls.RDS_ENDPOINT}:{cls.RDS_PORT}/{cls.RDS_DATABASE}"
        elif cls.RDS_ENGINE in ['postgresql', 'postgres']:
            return f"postgresql://{cls.RDS_USERNAME}:{cls.RDS_PASSWORD}@{cls.RDS_ENDPOINT}:{cls.RDS_PORT}/{cls.RDS_DATABASE}"
        elif cls.RDS_ENGINE in ['sqlserver', 'mssql']:
            return f"mssql+pyodbc://{cls.RDS_USERNAME}:{cls.RDS_PASSWORD}@{cls.RDS_ENDPOINT}:{cls.RDS_PORT}/{cls.RDS_DATABASE}?driver=ODBC+Driver+18+for+SQL+Server"
        else:
            raise ValueError(f"Engine no soportado: {cls.RDS_ENGINE}")


# Configuración de logging
LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
        },
        'colored': {
            '()': 'colorlog.ColoredFormatter',
            'format': '%(log_color)s%(asctime)s [%(levelname)s] %(name)s: %(message)s',
            'log_colors': {
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white',
            }
        }
    },
    'handlers': {
        'console': {
            'level': Config.LOG_LEVEL,
            'class': 'logging.StreamHandler',
            'formatter': 'colored'
        },
        'file': {
            'level': 'DEBUG',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': f'{Config.LOGS_DIR}/migration.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'formatter': 'standard'
        },
        'error_file': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': f'{Config.LOGS_DIR}/error.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'formatter': 'standard'
        }
    },
    'loggers': {
        '': {  # root logger
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG',
            'propagate': False
        }
    }
}