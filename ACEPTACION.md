# Matriz de aceptación

Ejecución local del 27 de diciembre de 2026 en Linux con Python 3.14, PostgreSQL 17 y Mailpit bajo Podman. Chromium ejecutó dos contextos independientes en /kanban/. Se ejecutaron 14 pruebas pytest para los 18 escenarios y las verificaciones auxiliares. Pasaron las 13 de la primera ejecución en 44.93 s y la prueba adicional de teclado en 4.94 s. También pasó la comprobación de filtros de Node. Los resultados siguientes describen las acciones ejercitadas.

## Comandos

Activa el entorno indicado en el README. Ejecuta desde backend excepto JS, que se ejecuta desde la raíz. Las letras de la matriz remiten a estos comandos.

| Clave | Comando |
|---|---|
| API | `python -m pytest -q tests/test_api.py` |
| WEB | `python -m pytest -q tests/test_browser.py` |
| JS | `node tests/filters.mjs` |
| Todo Python | `python -m pytest -q -s --tb=short` |
| Teclado | `python -m pytest -q -s --tb=short tests/test_browser.py::test_p12_keyboard_order` |
| Carga | `python -m pytest -q -s tests/test_load.py` |
| Migración | `python -m pytest -q tests/test_migration.py` |

## Requisitos, archivos y evidencia

Las rutas de Python parten de backend/app y las del cliente de frontend/js. El estado aprobado corresponde a las comprobaciones locales indicadas.

| Caso | RF | Archivos principales | Prueba | Resultado y evidencia |
|---|---|---|---|---|
| P01 | RF01, RF02 | routes/auth.py, services.py, models.py | API | Aprobado. Alta repetida con mayúsculas, Argon2id válido y tres columnas personales vinculadas al dueño |
| P02 | RF01 | security.py, routes/auth.py, auth.js | API, WEB | Aprobado. Ingreso previo denegado, verificación por enlace y sesión cerrada rechazada |
| P03 | RF01 | routes/auth.py, mail.py, security.py, auth.js | API, WEB | Aprobado. Enlaces vencidos y usados rechazados, revocación, límite 429 e ingreso con nueva clave |
| P04 | RF02 | access.py, routes/boards.py | API | Aprobado. Consulta de revisión ajena 404 e invitación personal 403 |
| P05 | RF03, RF04 | routes/boards.py, boards.js, invitations.js | API, WEB | Aprobado. Invitación previa al alta y acceso únicamente al aceptar el equipo invitado |
| P06 | RF04 | routes/boards.py, access.py | API | Aprobado. Tercero rechazado, rechazo explícito, revocación, caducidad y duplicado |
| P07 | RF04 | mail.py, routes/boards.py | API | Aprobado. Fallo simulado, reenvío por Mailpit y dos aceptaciones concurrentes con resultados 200 y 409 |
| P08 | RF05, RF10 | routes/boards.py, invitations.js | API, WEB | Aprobado. Dueño protegido, salida y retirada limpian asignaciones activas y archivadas y bloquean el acceso |
| P09 | RF06 | routes/content.py, boards.js | API | Aprobado. Orden, cambio de nombre y marca final, bloqueo de eliminación y eliminación de anterior vacía |
| P10 | RF07 | routes/content.py, cards.js | API, WEB | Aprobado. Fecha anulada, archivo, eliminación de columna y restauración con descripción y subtareas |
| P11 | RF08 | routes/content.py, cards.js | API, WEB | Aprobado. Progreso 2/3 tras nuevo ingreso, desmarcado, edición y borrado |
| P12 | RF09 | routes/content.py, cards.js | API, WEB | Aprobado. Orden C,A y B persistido por API, arrastre en escritorio y secuencia completa por teclado a 360 y 1440 px tras recargar e ingresar de nuevo |
| P13 | RF09, RF12 | access.py, routes/content.py, boards.js | API, WEB | Aprobado. Dos escrituras sobre igual revisión, una confirmación y un 409, borrador conservado y rollback ante índice inválido |
| P14 | RF10 | routes/content.py, access.py, cards.js | API | Aprobado. Asignación condicionada a membresía y rechazo de persona o columna ajena |
| P15 | RF07, RF11 | filters.js, cards.js | JS, WEB | Aprobado. Filtros combinados y limpieza, ayer, hoy y exclusión de tareas terminadas del vencimiento |
| P16 | RF12 | state.js, http.js, boards.js | WEB | Aprobado. Propagación dentro de 15 s, edición desconectada con reintento manual y pérdida de acceso |
| P17 | RF01–RF12 | main.py, schemas.py, access.py, dialogs.js | API, WEB | Aprobado. HTML literal, preflight aceptado y rechazado, validación sin contraseña, ruta cruzada y 401 |
| P18 | RF03–RF12 | index.html, css/app.css, dialogs.js, cards.js | WEB | Aprobado. Dos contextos a 360 y 1440 px, foco tras Escape, archivo, teclado y ancho de página |

## Verificaciones adicionales

- Arranque y migración aprobados. El ensayo creó una base vacía, ejecutó dos upgrades, verificó las tablas y la ausencia del permiso CREATE para la aplicación, y eliminó la base temporal.
- Rendimiento aprobado localmente. GET del tablero caliente con 300 tarjetas, 900 subtareas y diez cuentas autenticadas. Cincuenta lecturas en diez hilos mediante TestClient, p95 inclusivo de 543 ms frente al objetivo de 1000 ms. No incluye latencia de internet.
- Se verificaron las tres clases de enlaces extraídos de Mailpit, el rechazo de configuración de producción incompleta, la exportación de 35 operaciones OpenAPI y la inyección de URL y CSP sobre una copia temporal.
- Se ejecutaron la suite completa y JS. Los comandos individuales permiten reproducir subconjuntos. Ruff pasó con la selección E4,E7,E9,F. Starlette emitió una advertencia de obsolescencia por el uso de httpx en TestClient.
- El primer recorrido de navegador de la sesión anterior agotó el tiempo buscando la columna por etiqueta. El selector por rol accesible resolvió el fallo. Docker no estaba instalado y el sandbox bloqueó localhost. Las pruebas usaron Podman con acceso autorizado.
- Los casos de API comparten recorridos por grupo y usan cuentas nuevas por prueba. Para caducidad se ajustaron fechas de los registros de prueba. Los anchos se probaron en un recorrido compartido entre escritorio y móvil. La prueba adicional de teclado repitió el orden de tres tarjetas en cada ancho. Queda pendiente validar en dispositivos físicos.
- Pendientes de infraestructura externa o distinta al entorno disponible quedan Windows, Docker Compose, Supabase con TLS, Render, Resend y la publicación real en GitHub Pages. No hubo despliegue ni mensajes a destinatarios reales.
