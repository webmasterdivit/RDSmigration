"""
RDS Migration Tool

Una aplicación Python containerizada con Docker para migrar bases de datos 
desde archivos SQL hacia Amazon RDS.

Características:
- Soporte para MySQL, PostgreSQL y SQL Server
- Migración automática de múltiples archivos SQL
- Logging detallado y rotación de logs
- Validación de archivos SQL antes de migración
- Interfaz de línea de comandos con rich output
- Configuración mediante variables de entorno
- Manejo de errores y reintentos automáticos

Usage:
    python app/main.py --help
"""

__version__ = "1.0.0"
__author__ = "RDS Migration Team"
__email__ = "support@rdsmigration.com"