# VEKTRA · IA de Night City (simulador de restaurante Cyberpunk)

## Cómo ejecutarlo
1. `pip install -r requirements.txt`
2. `streamlit run app.py` (queda abierta a toda la red por `.streamlit/config.toml`)

## Los dos teléfonos (mismo Wi-Fi que el computador)
- **Cliente:** `http://TU_IP:8501`. No ve fechas de vencimiento ni la despensa. Flujo: QR → alergias y dieta → presupuesto → gustos → propuestas → enviar a cocina.
- **Chef / cocina:** misma dirección. En el panel lateral (flecha `>` arriba a la izquierda) está **🔒 Personal autorizado**:
  inicia sesión y la pantalla pasa a ser el panel de cocina. Usuario inicial `CHEF`, contraseña `1234` (cámbiala en Ajustes).
  "Cerrar sesión" (panel lateral) vuelve a la vista de cliente.
  Ve la comanda con la verificación (alérgenos, despensa, precio), aprueba o rechaza, y escribe indicaciones.

## Acceso con usuario y contraseña
Hay dos roles:
- **Chef (acceso total):** Comandas, Datos, Platos, Usuarios y Ajustes.
- **Cocina:** Comandas, Datos (ventas, historial, despensa) y cambiar su propia contraseña.

Pestañas del Chef:
- **📦 Datos:** ventas, historial de todos los pedidos, despensa en vivo y edición del inventario.
- **🍽️ Platos:** agregar platos nuevos, cambiarles el nombre o la receta (fijos, proteínas permitidas, base, cantidad de
  vegetales/salsas/complementos), ocultarlos o eliminarlos. También permite agregar ingredientes nuevos.
  Los cambios los ven los clientes en el siguiente pedido; los pedidos ya hechos conservan su nombre.
- **👥 Usuarios:** crear usuarios con contraseña, cambiar contraseñas o roles y eliminarlos. Siempre debe quedar al menos un Chef.
Las contraseñas se guardan cifradas (PBKDF2) en `restaurante.db`.
- **Demo del error de la IA:** en la comanda, "Simular error IA" marca una traza de alérgeno; el chef debe rechazar y
  Vektra le propone al cliente otros platos sin esa salsa.

## Salchipapa
Está en el menú como `SALCHIPAPA CYBER` (papa a la francesa, salchicha o chorizo, salsas y queso). También sale en "Sorpréndeme".
Ingredientes y precios: lista `_INV` en `core.py`; los platos se editan desde Chef → Platos.

## WhatsApp
Números que reciben el pedido (editables en Chef → Ajustes, solo rol Chef): 302 201 7697, 311 517 8861 y 314 585 9306.
- **Por defecto (gratis):** al enviar el pedido, al cliente le salen 3 botones, uno por número, con el mensaje ya escrito.
  Toca el botón y WhatsApp se abre listo para enviar.
- **Automático (sin tocar nada):** requiere una cuenta de Twilio con WhatsApp. Antes de iniciar la app define:
  `TWILIO_SID`, `TWILIO_TOKEN` y `TWILIO_FROM` (ej. `+14155238886`). Con el sandbox de Twilio, cada número debe
  unirse primero con el código que Twilio indique. Esta parte no pude probarla en mi entorno.

## Si el otro teléfono no abre la página
- Mismo Wi-Fi en ambos; permite Python/Streamlit en el firewall de Windows (red privada).
- Averigua la IP del computador con `ipconfig` (Windows) o `ifconfig` (Mac/Linux).

## Personalizar
Nombres del restaurante y del asistente, números por defecto y precios (`MARKUP`): arriba de `core.py`.

> Si ya tenías un `restaurante.db` de la versión anterior, se conserva: al abrir la app se crean el usuario `CHEF` y la tabla de platos automáticamente.
