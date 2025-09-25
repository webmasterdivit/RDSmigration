# Directorio de Archivos SQL

Este directorio es donde debes colocar los archivos SQL que deseas migrar a RDS.

## Formatos Soportados

- **Extensiones**: `.sql`, `.SQL`
- **Codificación**: UTF-8 (recomendado), Latin-1 (soporte automático)
- **Tamaño máximo**: 500 MB por archivo

## Ejemplos de Archivos SQL Válidos

### 1. Archivo de Schema (schema.sql)
```sql
-- Crear tablas
CREATE TABLE usuarios (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE productos (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(200) NOT NULL,
    precio DECIMAL(10,2),
    categoria_id INT,
    stock INT DEFAULT 0
);
```

### 2. Archivo de Datos (data.sql)
```sql
-- Insertar datos
INSERT INTO usuarios (nombre, email) VALUES 
('Juan Pérez', 'juan@example.com'),
('María García', 'maria@example.com'),
('Carlos López', 'carlos@example.com');

INSERT INTO productos (nombre, precio, stock) VALUES 
('Laptop Dell', 899.99, 10),
('Mouse Logitech', 25.50, 50),
('Teclado Mecánico', 120.00, 25);
```

### 3. Dump Completo de Base de Datos
```sql
-- Dump generado por mysqldump o pg_dump
SET FOREIGN_KEY_CHECKS=0;

DROP TABLE IF EXISTS `tabla_ejemplo`;
CREATE TABLE `tabla_ejemplo` (
  `id` int NOT NULL AUTO_INCREMENT,
  `data` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO `tabla_ejemplo` VALUES 
(1,'Dato 1'),
(2,'Dato 2'),
(3,'Dato 3');

SET FOREIGN_KEY_CHECKS=1;
```

## Orden de Procesamiento

Los archivos se procesan en orden alfabético. Para controlar el orden de ejecución, puedes usar prefijos numéricos:

```
sql_files/
├── 01_schema.sql          # Se ejecuta primero
├── 02_data.sql           # Se ejecuta segundo  
├── 03_indices.sql        # Se ejecuta tercero
└── 04_procedures.sql     # Se ejecuta último
```

## Comandos Útiles para Generar Dumps

### MySQL
```bash
# Dump completo con datos
mysqldump -h localhost -u user -p database_name > dump.sql

# Solo estructura (schema)
mysqldump -h localhost -u user -p --no-data database_name > schema.sql

# Solo datos
mysqldump -h localhost -u user -p --no-create-info database_name > data.sql
```

### PostgreSQL
```bash
# Dump completo
pg_dump -h localhost -U user -d database_name > dump.sql

# Solo estructura
pg_dump -h localhost -U user -d database_name --schema-only > schema.sql

# Solo datos  
pg_dump -h localhost -U user -d database_name --data-only > data.sql
```

### SQL Server
```bash
# Usando sqlcmd
sqlcmd -S server -d database -E -Q "BACKUP DATABASE database TO DISK='backup.bak'"

# O exportar como SQL script desde SQL Server Management Studio
```

## Validación Automática

La aplicación valida automáticamente cada archivo antes de la migración:

- ✅ Verifica que el archivo existe y es legible
- ✅ Valida la codificación (UTF-8 o Latin-1)
- ✅ Verifica el tamaño del archivo
- ✅ Analiza la sintaxis SQL básica
- ✅ Cuenta el número de sentencias SQL

## Notas Importantes

1. **Backup**: Siempre haz un backup de tu RDS antes de ejecutar migraciones
2. **Transacciones**: Cada archivo se ejecuta dentro de una transacción
3. **Errores**: Si un archivo falla, la transacción se revierte
4. **Logs**: Todos los errores se registran en `/app/logs/`

## Ejemplo de Uso

```bash
# Colocar archivos SQL
cp mi_database.sql sql_files/

# Ejecutar migración
docker-compose up --build

# O migrar archivo específico
docker-compose exec rds-migration python app/main.py migrate --file mi_database.sql
```