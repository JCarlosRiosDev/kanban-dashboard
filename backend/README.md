# Servicio HTTP

Ejecuta los comandos desde backend con el entorno virtual activo. Consulta la guía de raíz para preparar la base. El contrato exportado se regenera con `python export.py`. Las 35 operaciones se sirven bajo /api/v1.

| Archivo de app/ | Responsabilidad |
|---|---|
| main, config | Rutas, CORS, errores saneados y configuración por entorno |
| models, db | SQLAlchemy Core, sesiones por solicitud y lecturas REPEATABLE READ |
| security, schemas | Argon2id, validación de tokens opacos, límites por operación y entradas Pydantic |
| routes/auth, mail | Identidad, tokens de un uso y entrega SMTP o HTTPS tras commit |
| access, services | Autorización, revisión y alta atómica de tablero con propietario |
| routes/boards | Membresía, ciclo de invitaciones y bloqueo tablero antes de invitación |
| routes/content | Instantáneas, orden diferido, archivo y relaciones de ruta |

La migración 001 congela el DDL y concede DML sobre las tablas de negocio. La tabla de Alembic queda reservada al migrador. Las restricciones diferidas se validan al confirmar. El alcance function de la dependencia garantiza el commit antes de enviar la respuesta. Las consultas parametrizadas usan el esquema kanban. Un error cancela la transacción salvo operaciones deliberadamente confirmadas como el registro de intentos fallidos.

Los valores de role son owner y member. Los mensajes de recuperación son genéricos. Ante fallo de entrega, solicita un enlace nuevo. Las invitaciones guardan delivery y siguen disponibles internamente. El adaptador de producción requiere MAIL_PROVIDER=resend. El cierre y la recuperación revocan sesiones en PostgreSQL. No habilites logs de cuerpos ni de cabeceras.

Las pruebas requieren servicios locales exclusivos. Crean cuentas aleatorias y mensajes de prueba que permanecen en ese entorno. La prueba de migración crea y elimina exclusivamente una base temporal propia con el administrador de desarrollo. El ensayo de carga inserta las tareas en bloque tras autenticar diez cuentas y aceptar sus invitaciones.
