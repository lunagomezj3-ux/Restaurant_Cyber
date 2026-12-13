"""Pantalla del CHEF (se abre en otro teléfono con la IP de la red)."""
import pandas as pd
import streamlit as st

import core as C

st.set_page_config(page_title=f"Chef · {C.RESTAURANTE}", page_icon="👨‍🍳", layout="centered")
C.init_db()
C.inject_css()
st.title("Cocina")

if not st.session_state.get("chef_ok"):
    pin = st.text_input("PIN del chef", type="password")
    if st.button("Entrar"):
        if pin == C.get_config("pin"):
            st.session_state.chef_ok = True
            st.rerun()
        else:
            st.error("PIN incorrecto. El PIN inicial es 1234.")
    st.stop()

tab_p, tab_i, tab_a = st.tabs(["🍳 Pedidos", "📦 Inventario", "⚙️ Ajustes"])


def _estado(pid, estado):
    C.cambiar_estado(pid, estado)


def _indicacion(pid):
    C.guardar_indicacion(pid, st.session_state.get(f"ind{pid}", ""))


# ------------------------------------------------------------ pedidos
with tab_p:
    @st.fragment(run_every=4)
    def lista():
        pedidos = C.listar_pedidos()
        nuevos = sum(1 for p in pedidos if p["estado"] == "Nuevo")
        antes = st.session_state.get("nuevos_antes", 0)
        if nuevos > antes:
            st.toast(f"🔔 Llegó un pedido nuevo ({nuevos} por aceptar)")
        st.session_state.nuevos_antes = nuevos
        st.caption(f"{nuevos} por aceptar · {len(pedidos)} activos · se actualiza solo cada 4 s")
        if not pedidos:
            st.info("No hay pedidos activos. Cuando un cliente confirme uno, aparece aquí.")
        for p in pedidos:
            clase = {"Nuevo": "nuevo", "En preparación": "prep", "Listo": "listo"}[p["estado"]]
            st.markdown(
                f"<div class='plato'><span class='pill {clase}'>{p['estado']}</span> "
                f"<span class='nivel'>#{p['id']} · Mesa {p['mesa']} · {p['cliente']} · {p['creado'][11:16]}</span>"
                f"<div class='nom'>{p['plato']}</div>"
                f"<div class='ing'>{', '.join(p['ingredientes'])}</div>"
                f"<div class='precio'>{C.dinero(p['precio'])}</div></div>",
                unsafe_allow_html=True,
            )
            if p["alergias"]:
                st.error(f"⚠️ Alergias: {p['alergias']} — verifica antes de preparar.")
            if p["notas"]:
                st.caption(f"Nota del cliente: {p['notas']}")
            st.text_input("Indicación para el cliente", value=p["indicacion"], key=f"ind{p['id']}",
                          on_change=_indicacion, args=(p["id"],), placeholder="Ej: tarda 12 minutos")
            b1, b2, b3 = st.columns(3)
            if p["estado"] == "Nuevo":
                b1.button("✅ Aceptar", key=f"a{p['id']}", on_click=_estado, args=(p["id"], "En preparación"))
                b2.button("❌ Rechazar", key=f"r{p['id']}", on_click=_estado, args=(p["id"], "Rechazado"))
            elif p["estado"] == "En preparación":
                b1.button("🍽️ Listo", key=f"l{p['id']}", on_click=_estado, args=(p["id"], "Listo"))
            else:
                b1.button("📦 Entregado", key=f"e{p['id']}", on_click=_estado, args=(p["id"], "Entregado"))
            if p["tel_cliente"]:
                msg = st.session_state.get(f"ind{p['id']}") or p["indicacion"] or "tu pedido va en camino."
                b3.link_button("📲 WhatsApp", C.wa_link(p["tel_cliente"], C.texto_para_cliente(p, msg)))
    lista()

# ------------------------------------------------------------ inventario y resumen
with tab_i:
    todos = C.listar_pedidos(solo_activos=False)
    cobrados = [p for p in todos if p["estado"] in ("En preparación", "Listo", "Entregado")]
    k1, k2, k3 = st.columns(3)
    k1.metric("Pedidos", len(cobrados))
    k2.metric("Ventas", C.dinero(sum(p["precio"] for p in cobrados)))
    k3.metric("Ticket promedio", C.dinero(sum(p["precio"] for p in cobrados) / len(cobrados)) if cobrados else "$0")
    inv = pd.DataFrame(C.get_inventario())[["nombre", "categoria", "stock", "costo", "dias"]]
    inv.columns = ["Ingrediente", "Categoría", "Stock", "Costo", "Días para vencer"]
    por_vencer = inv[(inv["Días para vencer"] <= 2) & (inv["Stock"] > 0)]
    if not por_vencer.empty:
        st.warning("Por vencer pronto: " + ", ".join(por_vencer["Ingrediente"]) + ". La IA ya los prioriza.")
    bajos = inv[inv["Stock"] <= 5]
    if not bajos.empty:
        st.error("Stock bajo: " + ", ".join(bajos["Ingrediente"]))
    editado = st.data_editor(inv, hide_index=True, use_container_width=True,
                             disabled=["Ingrediente", "Categoría"], key="inv_editor")
    if st.button("Guardar inventario"):
        C.guardar_inventario(list(zip(editado["Ingrediente"], editado["Stock"], editado["Costo"],
                                      editado["Días para vencer"])))
        st.success("Inventario guardado.")

# ------------------------------------------------------------ ajustes
with tab_a:
    tel = st.text_input("WhatsApp del chef", value=C.get_config("tel_chef"), placeholder="300 123 4567")
    pin = st.text_input("PIN del chef", value=C.get_config("pin"), type="password")
    if st.button("Guardar ajustes"):
        C.set_config("tel_chef", tel.strip())
        C.set_config("pin", pin.strip() or "1234")
        st.success("Ajustes guardados.")
    st.divider()
    st.markdown("**Conexión de red**")
    C.panel_red()
    st.divider()
    if st.button("🧪 Crear pedido de prueba"):
        p, _ = C.generar(dict(presupuesto=30000, tipo="Sorpréndeme", favoritos=[], evitar=[], sabores=["ahumado"],
                              picante=1, porcion="Normal", alergias=["frutos secos"], vegetariano=False))
        if p:
            C.crear_pedido("7", "Cliente demo", "", p[0], ["frutos secos"], "Pedido de prueba")
            st.success("Pedido de prueba creado. Míralo en la pestaña Pedidos.")
