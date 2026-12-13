# VEKTRA · IA de Night City (simulador de restaurante Cyberpunk)

## Cómo ejecutarlo
1. `pip install -r requirements.txt`
2. `streamlit run app.py` (queda abierta a toda la red por `.streamlit/config.toml`)
3. En el panel lateral, "Conexión de red (IP)", salen la IP del computador y el QR de la mesa.

## Los dos teléfonos (mismo Wi-Fi que el computador)
- **Cliente:** `http://TU_IP:8501` (o el QR). Flujo: QR → alergias y dieta → presupuesto → gustos → propuestas → enviar a cocina.
- **Chef:** `http://TU_IP:8501/Chef` · PIN inicial `1234`.
  Ve la comanda con la verificación (alérgenos, despensa, precio), aprueba o rechaza, y escribe indicaciones.
- **Demo del error de la IA:** en la comanda, "Simular error IA" marca una traza de alérgeno; el chef debe rechazar y
  Vektra le propone al cliente otros platos sin esa salsa.

## Salchipapa
Está en el menú como `SALCHIPAPA CYBER` (papa a la francesa, salchicha o chorizo, salsas y queso). También sale en "Sorpréndeme".
Ingredientes y precios: lista `_INV` y `TIPOS` en `core.py`.

## WhatsApp
Números que reciben el pedido (editables en Chef → Ajustes): 302 201 7697, 311 517 8861 y 314 585 9306.
- **Por defecto (gratis):** al enviar el pedido, al cliente le salen 3 botones, uno por número, con el mensaje ya escrito.
  Toca el botón y WhatsApp se abre listo para enviar.
- **Automático (sin tocar nada):** requiere una cuenta de Twilio con WhatsApp. Antes de iniciar la app define:
  `TWILIO_SID`, `TWILIO_TOKEN` y `TWILIO_FROM` (ej. `+14155238886`). Con el sandbox de Twilio, cada número debe
  unirse primero con el código que Twilio indique. Esta parte no pude probarla en mi entorno.

## Si el otro teléfono no abre la página
- Mismo Wi-Fi en ambos; permite Python/Streamlit en el firewall de Windows (red privada).
- Revisa la IP con `ipconfig` (Windows) o `ifconfig` (Mac/Linux).

## Personalizar
Nombres del restaurante y del asistente, números por defecto, menú y precios (`MARKUP`): arriba de `core.py`.
