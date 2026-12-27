# Cliente Trazo

Abre index.html desde un servidor HTTP. Todas las rutas de recursos son relativas. No se requiere compilación. La raíz de la API está en js/config.js y su origen permitido en la CSP de index.html. El workflow configura ambos sobre una copia.

| Módulo en js/ | Responsabilidad |
|---|---|
| main, auth | Arranque, consumo explícito de fragmentos, formularios de acceso y perfil |
| http, state | Bearer en memoria, limpieza ante 401 y descarte por generación de navegación |
| boards | Navegación, columnas, revisión cada 10 s en pestaña visible y conflictos |
| invitations | Bandeja, invitaciones enviadas y gestión de miembros |
| cards, filters | Detalle y subtareas, archivo, arrastre, movimiento por posición y fechas de Ciudad de México |
| dialogs | Construcción de controles con texto seguro, foco nativo y confirmación al descartar |

Cada diálogo conserva su revisión de apertura. Si otro usuario escribe, la API devuelve 409. El panel sigue abierto y permite comparar con la instantánea actual y decidir si se reintenta. Las subtareas se guardan de forma independiente. Un filtro activo permite enviar al final real de la columna mediante «Mover a». La interfaz muestra índices desde uno y la API los recibe desde cero.

La sesión se pierde al recargar. Usa Tab y Enter para navegar, Escape para cerrar un panel y las flechas para recorrer el carril enfocado. El inicio de sesión se solicita también al abrir enlaces en otra pestaña.
