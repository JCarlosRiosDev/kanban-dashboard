# Preparación de publicación

Este procedimiento queda para una publicación autorizada. Los ensayos locales no crean cuentas externas ni envían correo real.

## Antes de compartir el repositorio

Revisa `git status`, `git ls-files documentation` y `git log --all -- documentation`. El commit inicial ya contenía un archivo de esa carpeta. Eliminarlo del índice y añadirlo a .gitignore protege los cambios futuros, pero el archivo anterior permanece en el historial. Evita publicar ese historial mientras contenga material privado. Para una primera publicación pública se puede preparar un repositorio limpio con una exportación del árbol revisado. Excluye también el ZIP, archivos .env y credenciales. Nunca uses el directorio completo de trabajo como artefacto.

## PostgreSQL en Supabase

1. Respalda la base y ensaya la restauración en otra instancia antes de cada migración. Conserva la revisión de Alembic y la versión de la aplicación.
2. Usa la conexión directa o el pooler en modo sesión para IPv4. Toma host, puerto, base y formato de usuario del panel de conexión. Codifica caracteres especiales de las credenciales en la URI. Usa el controlador postgresql+psycopg y añade `?sslmode=verify-full&sslrootcert=/ruta/al/certificado.crt` con el certificado raíz correspondiente en cada entorno.
3. Provisiona dos roles de inicio de sesión con contraseñas distintas desde una consola administrativa segura. El rol migrador debe ser propietario del esquema kanban. El rol kanban_app recibe USAGE y permisos DML de la migración. No uses las claves de init.sql en producción. Un ejemplo para una base nueva, antes de asignar las contraseñas por canal seguro, es el siguiente.

```sql
CREATE ROLE migrator LOGIN;
CREATE ROLE kanban_app LOGIN;
CREATE SCHEMA kanban AUTHORIZATION migrator;
REVOKE ALL ON SCHEMA kanban FROM PUBLIC, anon, authenticated;
```

4. Mantén kanban fuera de los esquemas expuestos por la API de datos. Asegura que el migrador pueda ejecutar CREATE SCHEMA IF NOT EXISTS sobre la base. Si es necesario, concede CREATE sobre la base al migrador durante la migración y revócalo después. Comprueba que kanban_app carezca de permisos de creación en kanban y acceso a la tabla de versiones.
5. Desde backend en un entorno seguro con dependencias instaladas, inyecta MIGRATION_DATABASE_URL para el migrador y ejecuta `python -m alembic upgrade head` y `python -m alembic current`. Retira esa variable al finalizar. Conserva solo DATABASE_URL de kanban_app en el servicio.

## FastAPI en Render

Revisa render.yaml antes de crear el servicio. Raíz backend, Python 3.14, instalación con `python -m pip install -r requirements.txt` e inicio con `uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log`. El despliegue automático queda desactivado. Monta el certificado raíz y ajusta sslrootcert a la ruta real.

| Variable privada del servicio | Valor esperado |
|---|---|
| APP_ENV | production |
| DATABASE_URL | URI TLS del rol kanban_app |
| FRONTEND_URL | https://usuario.github.io/kanban/ con la ruta real y barra final |
| CORS_ORIGINS | https://usuario.github.io sin ruta ni barra final |
| MAIL_PROVIDER | resend |
| MAIL_FROM | Dirección de un dominio verificado |
| MAIL_API_KEY | Clave del proveedor almacenada como secreto |

Comprueba la salud en /api/v1/health y la conexión en /api/v1/ready. Revisa el límite de conexiones frente a los cinco slots del pool y cinco adicionales por proceso definidos en app/db.py. Verifica que el proxy de confianza entregue la IP correcta para los límites de intentos. No registres cuerpos, tokens ni cabeceras de autorización.

## GitHub Pages

Selecciona GitHub Actions como origen. Define la variable pública de repositorio API_BASE_URL con la dirección HTTPS de Render terminada en /api/v1, sin barra final. Ejecuta manualmente el workflow Publicar Trazo en la revisión aprobada. El script frontend-config.py prepara config.js y connect-src en la copia del runner. Solo frontend/ se incluye en el artefacto. Revisa el contenido publicado antes de distribuir la URL.

## Verificación y recuperación

Comprueba OPTIONS con el origen permitido y otro ajeno. En un entorno controlado verifica que los enlaces de alta, recuperación e invitación abran el subdirectorio correcto. Valida con dos cuentas la aceptación, la asignación y el movimiento. Interrumpe la conexión y verifica que no se repitan escrituras sin intervención.

Para cambios posteriores aplica primero migraciones compatibles. Si falla una publicación, recupera los artefactos previos de API y Pages y comprueba salud y revisión. La migración inicial carece de downgrade destructivo. Ante incompatibilidad de datos usa el respaldo ensayado en una instancia separada, valida la integridad y planifica el cambio de conexión antes de sustituir la base.
