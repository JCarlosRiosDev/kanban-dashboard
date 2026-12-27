# Trazo · Kanban

Organiza tareas privadas y colabora por invitación en tableros de equipo. La interfaz está en español. Cada registro crea un tablero personal con To Do, Doing y Done. La persona invitada debe verificar su correo y aceptar antes de obtener acceso.

[Cliente web](frontend/README.md) · [API y persistencia](backend/README.md) · [Contrato OpenAPI](backend/openapi.json) · [Matriz de aceptación](ACEPTACION.md) · [Publicación](PUBLICACION.md)

## Entorno local

Usa Python 3.14, Docker con Compose v2 y, para probar filtros, Node.js 22.23 o posterior. Ejecuta desde la raíz. Reserva los puertos 5432, 1025, 8025, 8000 y 5500. Las claves de ejemplo solo sirven para desarrollo local. La instalación crea dos roles en el primer arranque de un volumen vacío. Espera a que PostgreSQL acepte conexiones antes de migrar.

### Linux con Bash

```bash
docker compose up -d
python3 -m venv .venv
source .venv/bin/activate
cd backend
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
alembic upgrade head
python -m uvicorn app.main:app --reload --no-access-log
```

Abre otra terminal en la raíz.

```bash
python3 -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

### Windows con PowerShell

```powershell
docker compose up -d
py -3.14 -m venv .venv
Set-Location backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --no-access-log
```

En otra terminal desde la raíz ejecuta `py -3.14 -m http.server 5500 --bind 127.0.0.1 --directory frontend`.

### Linux con Podman sin Compose

En el entorno utilizado para la entrega ya existen los contenedores. Para volver a iniciarlos usa `podman start kanban-test-db kanban-test-mail`. En una instalación nueva, en lugar de Docker Compose puedes preparar ambos así desde la raíz.

```bash
podman run -d --name kanban-test-db -p 127.0.0.1:5432:5432 -e POSTGRES_DB=kanban -e POSTGRES_PASSWORD=local_admin docker.io/library/postgres:17-alpine
podman run -d --name kanban-test-mail -p 127.0.0.1:8025:8025 -p 127.0.0.1:1025:1025 docker.io/axllent/mailpit:v1.27
until podman exec kanban-test-db pg_isready -h 127.0.0.1 -U postgres; do sleep 1; done
podman exec -i kanban-test-db psql -v ON_ERROR_STOP=1 -U postgres kanban < backend/init.sql
```

Continúa con el entorno Python de Linux. Conserva el contenedor de PostgreSQL para mantener sus datos.

### Primer recorrido

1. Comprueba [salud](http://localhost:8000/api/v1/health) y [conexión a la base](http://localhost:8000/api/v1/ready). La [API interactiva](http://localhost:8000/docs) permite revisar operaciones.
2. En [Trazo](http://localhost:5500/) registra un correo de prueba de example.com y una contraseña de 15 a 128 caracteres. Abre [Mailpit](http://localhost:8025/), sigue el enlace y confirma. Vuelve a ingresar. Usa localhost como host para coincidir con CORS.
3. Crea un equipo e invita otro correo desde Miembros. En una segunda ventana privada registra y verifica esa cuenta. Acepta en Inicio y comprueba que cada usuario conserva su propio tablero personal.
4. Asigna una tarea al nuevo miembro. Agrega subtareas y muévela con el botón «Mover a» o arrastrándola. Los cambios aparecen en la otra pestaña activa tras la consulta periódica. Recargar exige volver a ingresar.

Detén los servidores con Ctrl+C. Usa `docker compose stop` o `podman stop kanban-test-db kanban-test-mail` para detener los servicios sin borrar datos.

## Pruebas y contrato

Usa una instalación local desechable con base migrada y Mailpit. Detén primero los servidores de los puertos 5500 y 8000. Playwright inicia sus propios servidores. Las pruebas generan cuentas y correos locales. El ensayo de migración necesita el administrador local de ejemplo y crea y elimina una base temporal.

Desde la raíz en Linux ejecuta lo siguiente.

```bash
source .venv/bin/activate
node tests/filters.mjs
cd backend
python -m playwright install chromium --only-shell
python -m pytest -q -s
python export.py
ruff check --select E4,E7,E9,F app tests
```

Desde la raíz en PowerShell ejecuta lo siguiente.

```powershell
node tests/filters.mjs
Set-Location backend
$python = "..\.venv\Scripts\python.exe"
& $python -m playwright install chromium --only-shell
& $python -m pytest -q -s
& $python export.py
& $python -m ruff check --select E4,E7,E9,F app tests
```

## Desarrollo

Crea ramas feature, fix, test o docs desde develop. Separa los commits por responsabilidad con Conventional Commits. Revisa la matriz y actualiza la documentación de cada módulo junto a sus cambios. Integra en develop después de las pruebas. Reserva main para versiones revisadas. La especificación privada y el entorno local están excluidos del seguimiento.
