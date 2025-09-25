# RDS Migration Tool

Una aplicación Python containerizada con Docker para migrar bases de datos desde archivos SQL hacia Amazon RDS.

## Características

- 🐳 **Containerizada con Docker** - Ejecución consistente en cualquier entorno
- 🐍 **Python 3.11** - Lenguaje principal de desarrollo
- 🗄️ **Soporte Multi-DB** - Compatible con MySQL, PostgreSQL y SQL Server
- ☁️ **AWS RDS** - Migración directa a instancias RDS
- 📁 **Archivos SQL** - Importación desde dumps y scripts SQL
- 🔐 **Configuración Segura** - Manejo de credenciales mediante variables de entorno

## Requisitos Previos

- Docker y Docker Compose instalados
- Acceso a AWS con credenciales configuradas
- Archivos SQL de las bases de datos a migrar

## Estructura del Proyecto

```
RDSmigration/
├── app/
│   ├── __init__.py
│   ├── main.py              # Punto de entrada de la aplicación
│   ├── config.py            # Configuración y variables de entorno
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py    # Conexiones a bases de datos
│   │   └── migration.py     # Lógica de migración
│   └── utils/
│       ├── __init__.py
│       └── logger.py        # Sistema de logging
├── sql_files/               # Directorio para archivos SQL
├── logs/                    # Directorio para logs
├── docker-compose.yml       # Configuración de Docker Compose
├── Dockerfile               # Imagen Docker
├── requirements.txt         # Dependencias Python
├── .env.example            # Ejemplo de variables de entorno
├── .gitignore
└── README.md
```

## Configuración

1. **Clonar el repositorio:**
   ```bash
   git clone <repository-url>
   cd RDSmigration
   ```

2. **Configurar variables de entorno:**
   ```bash
   cp .env.example .env
   # Editar .env con tus credenciales y configuración
   ```

3. **Colocar archivos SQL:**
   ```bash
   # Copiar tus archivos SQL al directorio sql_files/
   cp /path/to/your/database.sql sql_files/
   ```

## Uso

### Con Docker Compose (Recomendado)

```bash
# Construir y ejecutar la aplicación
docker-compose up --build

# Ejecutar en segundo plano
docker-compose up -d --build

# Ver logs
docker-compose logs -f

# Detener la aplicación
docker-compose down
```

### Con Docker

```bash
# Construir la imagen
docker build -t rds-migration .

# Ejecutar el contenedor
docker run --env-file .env -v $(pwd)/sql_files:/app/sql_files -v $(pwd)/logs:/app/logs rds-migration
```

### Desarrollo Local

```bash
# Crear entorno virtual
python -m venv venv
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar la aplicación
python app/main.py
```

## Variables de Entorno

Configurar las siguientes variables en el archivo `.env`:

```env
# AWS Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=us-east-1

# RDS Configuration
RDS_ENDPOINT=your-rds-endpoint.amazonaws.com
RDS_PORT=3306
RDS_DATABASE=your_database_name
RDS_USERNAME=your_username
RDS_PASSWORD=your_password
RDS_ENGINE=mysql  # mysql, postgresql, sqlserver

# Application Configuration
LOG_LEVEL=INFO
BATCH_SIZE=1000
MAX_RETRIES=3
```

## Tipos de Base de Datos Soportadas

- **MySQL** - Puerto por defecto: 3306
- **PostgreSQL** - Puerto por defecto: 5432
- **SQL Server** - Puerto por defecto: 1433

## Ejemplos de Uso

### Migrar una base de datos MySQL

```bash
# Configurar .env para MySQL
RDS_ENGINE=mysql
RDS_PORT=3306

# Colocar archivo SQL
cp mysql_dump.sql sql_files/

# Ejecutar migración
docker-compose up --build
```

### Migrar múltiples bases de datos

La aplicación puede procesar múltiples archivos SQL en el directorio `sql_files/`. Cada archivo será procesado secuencialmente.

## Logging

Los logs se guardan en el directorio `logs/` con rotación automática:
- `migration.log` - Log general de la aplicación
- `error.log` - Solo errores y excepciones

## Contribuir

1. Fork el repositorio
2. Crear una rama para tu feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit tus cambios (`git commit -am 'Agregar nueva funcionalidad'`)
4. Push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Crear un Pull Request

## Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo `LICENSE` para más detalles.

## Soporte

Para reportar bugs o solicitar nuevas funcionalidades, crear un issue en el repositorio de GitHub.

## Roadmap

- [ ] Soporte para MongoDB
- [ ] Interface web para monitoreo
- [ ] Migración incremental
- [ ] Validación de integridad de datos
- [ ] Soporte para cifrado de archivos SQL