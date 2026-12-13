"""Pantalla del CHEF (se abre en otro teléfono con la IP de la red)."""
import os

import pandas as pd
import streamlit as st

import core as C

st.set_page_config(page_title=f"Cocina · {C.RESTAURANTE}", page_icon="👨‍🍳", layout="centered")
C.init_db()
C.inject_css(ancho=760, marco=False)
st.title("COCINA")

if not st.session_state.get("chef_ok"):
    pin = st.text_input("PIN del chef", type="password")
    if st.button("Entrar", type="primary"):
        if pin == C.get_config("pin"):
            st.session_state.chef_ok = True
            st.rerun()
        else:
            st.error("PIN incorrecto. El PIN inicial es 1234.")
    st.stop()

tab_p, tab_i, tab_a = st.tabs(["🍳 Comandas", "📦 Despensa", "⚙️ Ajustes"])


def _estado(pid, estado):
    C.cambiar_estado(pid, estado)


def _riesgo(pid, alergia):
    C.set_riesgo(pid, alergia)


def _indicacion(pid):
    C.guardar_indicacion(pid, st.session_state.get(f"ind{pid}", ""))


# ------------------------------------------------------------ comandas
with tab_p:
    @st.fragment(run_every=4)
    def lista():
        pedidos = C.listar_pedidos()
        nuevos = sum(1 for p in pedidos if p["estado"] == "Nuevo")
        if nuevos > st.session_state.get("nuevos_antes", 0):
            st.toast(f"🔔 Llegó un pedido nuevo ({nuevos} por aceptar)")
        st.session_state.nuevos_antes = nuevos
        st.caption(f"{nuevos} por aceptar · {len(pedidos)} activos · se actualiza solo cada 4 s")
        if not pedidos:
            st.info("Aún no hay comandas. Cuando un cliente confirme un pedido, aparece aquí.")
        for p in pedidos:
            clase = {"Nuevo": "nuevo", "En preparación": "prep", "Listo": "listo"}[p["estado"]]
            chk = C.verificar(p)
            bloqueado = not chk[0][0]
            alergias = [a.strip() for a in p["alergias"].split(",") if a.strip()]
            pills = "".join(f"<span class='pill al'>Alergia: {C.esc(a)}</span>" for a in alergias) \
                or "<span class='pill'>Sin alergias</span>"
            checks = "".join(f"<div class='ck {'ok' if ok else 'no'}'>{'✔' if ok else '✖'} {C.esc(t)}</div>" for ok, t in chk)
            st.markdown(
                f"<div class='card'><span class='pill {clase}'>{p['estado']}</span> "
                f"<span class='note'>#{p['id']} · Mesa {C.esc(p['mesa'])} · {C.esc(p['cliente'])} · {p['creado'][11:16]}</span>"
                f"<div style='margin-top:6px'><b>{C.esc(p['plato'])}</b><span class='pr'>{C.dinero(p['precio'])}</span></div>"
                f"<p>{C.esc(', '.join(p['ingredientes']))}</p><div style='margin:6px 0'>{pills}</div>{checks}</div>",
                unsafe_allow_html=True,
            )
            if p["notas"]:
                st.caption(f"Nota del cliente: {p['notas']}")
            st.text_input("Indicación para el cliente", value=p["indicacion"], key=f"ind{p['id']}",
                          on_change=_indicacion, args=(p["id"],), placeholder="Ej: tarda 12 minutos")
            b1, b2, b3 = st.columns(3)
            if p["estado"] == "Nuevo":
                b1.button("✅ Aprobar", key=f"a{p['id']}", disabled=bloqueado, type="primary",
                          on_click=_estado, args=(p["id"], "En preparación"))
                b2.button("❌ Rechazar", key=f"r{p['id']}", on_click=_estado, args=(p["id"], "Rechazado"))
                if alergias and not p["riesgo"]:
                    b3.button("🧪 Simular error IA", key=f"s{p['id']}", on_click=_riesgo, args=(p["id"], alergias[0]))
            elif p["estado"] == "En preparación":
                b1.button("🍽️ Listo", key=f"l{p['id']}", type="primary", on_click=_estado, args=(p["id"], "Listo"))
            else:
                b1.button("📦 Entregado", key=f"e{p['id']}", type="primary", on_click=_estado, args=(p["id"], "Entregado"))
            if p["tel_cliente"]:
                msg = st.session_state.get(f"ind{p['id']}") or p["indicacion"] or "tu pedido va en camino."
                st.link_button("📲 Escribirle al cliente por WhatsApp", C.wa_link(p["tel_cliente"], C.texto_para_cliente(p, msg)))
    lista()

# ------------------------------------------------------------ despensa y resumen
with tab_i:
    todos = C.listar_pedidos(solo_activos=False)
    cobrados = [p for p in todos if p["estado"] in ("En preparación", "Listo", "Entregado")]
    k1, k2, k3 = st.columns(3)
    k1.metric("Pedidos", len(cobrados))
    k2.metric("Ventas", C.dinero(sum(p["precio"] for p in cobrados)))
    k3.metric("Ticket promedio", C.dinero(sum(p["precio"] for p in cobrados) / len(cobrados)) if cobrados else "$0")
    activos = {n for p in C.listar_pedidos() if p["estado"] == "En preparación" for n in p["ingredientes"]}
    st.markdown(C.html_despensa(activos, limite=14), unsafe_allow_html=True)
    inv = pd.DataFrame(C.get_inventario())[["nombre", "categoria", "stock", "costo", "dias"]]
    inv.columns = ["Ingrediente", "Categoría", "Stock", "Costo", "Días para vencer"]
    bajos = inv[inv["Stock"] <= 5]
    if not bajos.empty:
        st.error("Stock bajo: " + ", ".join(bajos["Ingrediente"]))
    with st.expander("Editar inventario"):
        editado = st.data_editor(inv, hide_index=True, use_container_width=True,
                                 disabled=["Ingrediente", "Categoría"], key="inv_editor")
        if st.button("Guardar inventario"):
            C.guardar_inventario(list(zip(editado["Ingrediente"], editado["Stock"], editado["Costo"],
                                          editado["Días para vencer"])))
            st.success("Inventario guardado.")

# ------------------------------------------------------------ ajustes
with tab_a:
    tels = st.text_area("WhatsApp que reciben los pedidos (uno por línea)", value="\n".join(C.get_telefonos()), height=110)
    pin = st.text_input("PIN del chef", value=C.get_config("pin"), type="password")
    if st.button("Guardar ajustes", type="primary"):
        C.set_telefonos(tels)
        C.set_config("pin", pin.strip() or "1234")
        st.success("Ajustes guardados.")
    if C.auto_activo():
        st.success("Envío automático por WhatsApp activo (Twilio).")
    else:
        st.info("Envío automático apagado: el cliente manda el pedido con los botones de WhatsApp. "
                "Para activarlo, mira INSTRUCCIONES.md.")
    st.divider()
    st.markdown("**Conexión de red**")
    C.panel_red()
    st.divider()
    if st.button("🧪 Crear pedido de prueba"):
        p, _ = C.generar(dict(presupuesto=30000, tipo="SALCHIPAPA CYBER", favoritos=[], evitar=[], sabores=["ahumado"],
                              picante=1, porcion="Normal", alergias=["huevo"], vegetariano=False))
        if p:
            C.crear_pedido("7", "Cliente demo", "", p[0], ["huevo"], "Pedido de prueba", 30000)
            st.success("Pedido de prueba creado. Míralo en Comandas.")
