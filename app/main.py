"""
Aplicación principal RDS Migration Tool
"""

import sys
import os
from pathlib import Path
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

# Agregar el directorio app al path para imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.config import Config
from app.utils.logger import setup_logging, MigrationLogger
from app.database.connection import test_connection, RDSManager
from app.database.migration import SQLFileMigrator

# Configurar console para rich
console = Console()
logger = MigrationLogger(__name__)


def display_banner():
    """Muestra el banner de la aplicación"""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                    RDS Migration Tool                     ║
    ║                                                           ║
    ║        Migración de archivos SQL hacia Amazon RDS        ║
    ║                      v1.0.0                              ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold blue")


def display_config_summary():
    """Muestra resumen de la configuración actual"""
    table = Table(title="Configuración Actual", show_header=True, header_style="bold magenta")
    table.add_column("Parámetro", style="cyan", no_wrap=True)
    table.add_column("Valor", style="white")
    
    # Ocultar información sensible
    masked_password = "*" * len(Config.RDS_PASSWORD) if Config.RDS_PASSWORD else "No configurado"
    masked_access_key = f"{Config.AWS_ACCESS_KEY_ID[:4]}***" if len(Config.AWS_ACCESS_KEY_ID) > 4 else "No configurado"
    
    config_items = [
        ("AWS Region", Config.AWS_REGION),
        ("AWS Access Key", masked_access_key),
        ("RDS Endpoint", Config.RDS_ENDPOINT),
        ("RDS Port", str(Config.RDS_PORT)),
        ("RDS Database", Config.RDS_DATABASE),
        ("RDS Username", Config.RDS_USERNAME),
        ("RDS Password", masked_password),
        ("RDS Engine", Config.RDS_ENGINE),
        ("SQL Files Directory", Config.SQL_FILES_DIR),
        ("Batch Size", str(Config.BATCH_SIZE)),
        ("Max Retries", str(Config.MAX_RETRIES)),
        ("Log Level", Config.LOG_LEVEL),
    ]
    
    for param, value in config_items:
        table.add_row(param, value)
    
    console.print(table)


def validate_configuration() -> bool:
    """
    Valida la configuración de la aplicación
    
    Returns:
        True si la configuración es válida
    """
    console.print("\n[bold yellow]Validando configuración...[/bold yellow]")
    
    errors = Config.validate()
    
    if errors:
        console.print("[bold red]❌ Errores de configuración encontrados:[/bold red]")
        for error in errors:
            console.print(f"  • {error}")
        return False
    
    console.print("[bold green]✅ Configuración válida[/bold green]")
    return True


@click.group()
@click.option('--log-level', default=None, help='Nivel de logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)')
def cli(log_level):
    """RDS Migration Tool - Migrar archivos SQL a Amazon RDS"""
    setup_logging(log_level)
    display_banner()


@cli.command()
def config():
    """Muestra la configuración actual"""
    display_config_summary()


@cli.command()
def test():
    """Prueba la conexión a RDS"""
    console.print("\n[bold yellow]Probando conexión a RDS...[/bold yellow]")
    
    if not validate_configuration():
        sys.exit(1)
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Conectando a RDS...", total=None)
        
        if test_connection():
            progress.update(task, description="[bold green]✅ Conexión exitosa")
            console.print("[bold green]✅ Conexión a RDS establecida correctamente[/bold green]")
        else:
            progress.update(task, description="[bold red]❌ Conexión fallida")
            console.print("[bold red]❌ No se pudo conectar a RDS[/bold red]")
            sys.exit(1)


@cli.command()
@click.option('--file', '-f', help='Migrar un archivo específico')
@click.option('--verify', is_flag=True, help='Verificar migración después de completar')
@click.option('--dry-run', is_flag=True, help='Simular migración sin ejecutar')
def migrate(file, verify, dry_run):
    """Ejecuta la migración de archivos SQL"""
    
    if dry_run:
        console.print("[bold yellow]🔍 MODO DRY RUN - No se ejecutarán cambios reales[/bold yellow]\n")
    
    if not validate_configuration():
        sys.exit(1)
    
    # Probar conexión primero
    console.print("[bold yellow]Verificando conexión a RDS...[/bold yellow]")
    if not test_connection():
        console.print("[bold red]❌ No se pudo conectar a RDS. Abortando migración.[/bold red]")
        sys.exit(1)
    
    console.print("[bold green]✅ Conexión verificada, iniciando migración...[/bold green]\n")
    
    # Crear migrador
    migrator = SQLFileMigrator()
    
    # Ejecutar migración
    if file:
        # Migrar archivo específico
        console.print(f"[bold blue]Migrando archivo: {file}[/bold blue]")
        if not dry_run:
            result = migrator.migrate_single_file(file)
            display_migration_result(result)
        else:
            console.print("[yellow]Archivo que se migraría:", file)
    else:
        # Migrar todos los archivos
        console.print("[bold blue]Migrando todos los archivos SQL...[/bold blue]")
        if not dry_run:
            stats = migrator.migrate_all_files()
            display_migration_stats(stats)
        else:
            files = migrator.discover_sql_files()
            console.print(f"[yellow]Se migrarían {len(files)} archivos")
    
    # Verificación post-migración
    if verify and not dry_run:
        console.print("\n[bold yellow]Ejecutando verificación post-migración...[/bold yellow]")
        if migrator.verify_migration():
            console.print("[bold green]✅ Verificación exitosa[/bold green]")
        else:
            console.print("[bold red]⚠️  Verificación con problemas[/bold red]")


@cli.command()
def verify():
    """Verifica el estado de la base de datos RDS"""
    if not validate_configuration():
        sys.exit(1)
    
    console.print("[bold yellow]Verificando estado de RDS...[/bold yellow]")
    
    migrator = SQLFileMigrator()
    if migrator.verify_migration():
        console.print("[bold green]✅ Base de datos RDS verificada correctamente[/bold green]")
    else:
        console.print("[bold red]❌ Problemas detectados en la verificación[/bold red]")
        sys.exit(1)


@cli.command()
def info():
    """Muestra información sobre la instancia RDS"""
    if not validate_configuration():
        sys.exit(1)
    
    try:
        rds_manager = RDSManager()
        # Extraer identificador de la instancia del endpoint
        db_identifier = Config.RDS_ENDPOINT.split('.')[0]
        
        console.print(f"[bold yellow]Obteniendo información de RDS: {db_identifier}[/bold yellow]")
        
        info = rds_manager.get_connection_info(db_identifier)
        
        table = Table(title=f"Información de RDS: {db_identifier}", show_header=True, header_style="bold magenta")
        table.add_column("Propiedad", style="cyan", no_wrap=True)
        table.add_column("Valor", style="white")
        
        for key, value in info.items():
            table.add_row(key.replace('_', ' ').title(), str(value))
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[bold red]❌ Error obteniendo información de RDS: {e}[/bold red]")
        sys.exit(1)


def display_migration_result(result):
    """Muestra el resultado de una migración individual"""
    if result['success']:
        panel = Panel(
            f"[bold green]✅ Migración exitosa[/bold green]\n\n"
            f"Archivo: {result['file_path']}\n"
            f"Sentencias ejecutadas: {result['statements_executed']}\n"
            f"Duración: {result['duration']:.2f} segundos",
            title="Resultado de Migración",
            border_style="green"
        )
    else:
        panel = Panel(
            f"[bold red]❌ Migración fallida[/bold red]\n\n"
            f"Archivo: {result['file_path']}\n"
            f"Error: {result['error']}\n"
            f"Duración: {result['duration']:.2f} segundos",
            title="Resultado de Migración",
            border_style="red"
        )
    
    console.print(panel)


def display_migration_stats(stats):
    """Muestra estadísticas de migración completa"""
    # Crear tabla de resumen
    table = Table(title="Resumen de Migración", show_header=True, header_style="bold magenta")
    table.add_column("Métrica", style="cyan", no_wrap=True)
    table.add_column("Valor", style="white")
    
    success_rate = (stats['files_success'] / stats['files_processed']) * 100 if stats['files_processed'] > 0 else 0
    
    metrics = [
        ("Archivos procesados", str(stats['files_processed'])),
        ("Exitosos", f"{stats['files_success']} ({success_rate:.1f}%)"),
        ("Fallidos", str(stats['files_failed'])),
        ("Total de sentencias", str(stats['total_statements'])),
        ("Tiempo total", f"{stats['total_time']:.2f} segundos"),
    ]
    
    for metric, value in metrics:
        table.add_row(metric, value)
    
    console.print(table)
    
    # Mostrar errores si existen
    if stats['errors']:
        console.print("\n[bold red]❌ Errores encontrados:[/bold red]")
        for error in stats['errors']:
            console.print(f"  • {error['file']}: {error['error']}")


if __name__ == '__main__':
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[bold yellow]⚠️  Operación cancelada por el usuario[/bold yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[bold red]❌ Error fatal: {e}[/bold red]")
        logger.critical(f"Error fatal en aplicación: {e}")
        sys.exit(1)