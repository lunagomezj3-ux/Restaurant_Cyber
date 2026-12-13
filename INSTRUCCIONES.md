# NEXUS KITCHEN · Simulador de restaurante Cyberpunk con IA

## Cómo ejecutarlo
1. Instala las librerías: `pip install -r requirements.txt`
2. Inicia la app: `streamlit run app.py`
   (ya queda abierta a toda la red gracias a `.streamlit/config.toml`)
3. Abre el panel lateral "Conexión de red (IP)" para ver la IP del computador, por ejemplo `192.168.1.15`.

## Los dos teléfonos (mismo Wi-Fi que el computador)
- **Teléfono del cliente:** `http://TU_IP:8501` (o escanea el QR del panel).
- **Teléfono del chef:** `http://TU_IP:8501/Chef` · PIN inicial `1234`.

## WhatsApp
- En el teléfono del chef: Ajustes → escribe su número de WhatsApp.
- El cliente confirma su pedido y le sale el botón "Avisar al chef por WhatsApp" (mensaje ya escrito).
- El chef puede escribirle al cliente con el botón "WhatsApp" de cada pedido, si el cliente dejó su número.
- El pedido le aparece al chef en su pantalla aunque nadie toque WhatsApp.

## Si el otro teléfono no abre la página
- Verifica que ambos estén en el mismo Wi-Fi.
- Permite Python/Streamlit en el firewall de Windows (red privada).
- Revisa la IP con `ipconfig` (Windows) o `ifconfig` (Mac/Linux).

## Personalizar
- Nombre del restaurante y del asistente: arriba de `core.py`.
- Menú, ingredientes, costos y precios (`MARKUP`): en `core.py`.
