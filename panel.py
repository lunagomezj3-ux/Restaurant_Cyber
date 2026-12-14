"""Panel del personal (chef / cocina). Vive en la misma app: se abre con el inicio de sesión del panel lateral."""
import pandas as pd
import streamlit as st

import core as C


def sesion_vigente():
    """Devuelve el usuario con sesión abierta (revalidado contra la base) o None."""
    ss = st.session_state
    s = ss.get("sesion")
    if not s:
        return None
    actual = next((u for u in C.listar_usuarios() if u["usuario"].lower() == s["usuario"].lower()), None)
    if not actual:                      # lo borraron: se cierra la sesión
        ss.pop("sesion", None)
        return None
    ss.sesion = actual                  # por si le cambiaron el rol
    return actual


def sidebar(actual):
    """Panel lateral: inicio de sesión para personal autorizado, o datos de la sesión abierta."""
    ss = st.session_state
    with st.sidebar:
        if actual:
            st.markdown(f"**{C.esc(actual['usuario'])}**", unsafe_allow_html=True)
            st.caption(C.ROLES[actual["rol"]])
            if st.button("Cerrar sesión", use_container_width=True):
                ss.pop("sesion", None)
                st.rerun()
            return
        with st.expander("🔒 Personal autorizado"):
            with st.form("login"):
                usuario = st.text_input("Usuario")
                clave = st.text_input("Contraseña", type="password")
                entrar = st.form_submit_button("Iniciar sesión", type="primary", use_container_width=True)
            if entrar:
                u = C.verificar_login(usuario, clave)
                if u:
                    ss.sesion = u
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos.")


def render(actual):
    ss = st.session_state
    yo, es_chef = actual["usuario"], actual["rol"] == "chef"
    st.title("COCINA")

    flash = ss.pop("flash", None)
    if flash:
        (st.success if flash[0] == "ok" else st.error)(flash[1])


    def listo(texto):
        """Mensaje que sobrevive al rerun."""
        ss.flash = ("ok", texto)
        st.rerun()


    nombres_tabs = ["🍳 Comandas", "📦 Datos"] + (["🍽️ Platos", "👥 Usuarios"] if es_chef else []) + ["⚙️ Ajustes"]
    tabs = st.tabs(nombres_tabs)
    tab_p, tab_i, tab_a = tabs[0], tabs[1], tabs[-1]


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
            def tarjeta(p):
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
            if pedidos:
                salchis = [x for x in pedidos if "salchipapa" in (x["tipo"] or "").lower()]
                otros = [x for x in pedidos if x not in salchis]
                for titulo, clase_sec, grupo in (("🍟 SALCHIPAPAS", "sp", salchis), ("🍽️ OTROS PLATOS", "ot", otros)):
                    st.markdown(f"<div class='sec {clase_sec}'>{titulo}<span>{len(grupo)}</span></div>", unsafe_allow_html=True)
                    if not grupo:
                        st.caption("Sin pedidos en este apartado.")
                    for x in grupo:
                        tarjeta(x)
        lista()

    # ------------------------------------------------------------ datos: ventas, historial y despensa
    with tab_i:
        todos = C.listar_pedidos(solo_activos=False)
        cobrados = [p for p in todos if p["estado"] in ("En preparación", "Listo", "Entregado")]
        k1, k2, k3 = st.columns(3)
        k1.metric("Pedidos", len(cobrados))
        k2.metric("Ventas", C.dinero(sum(p["precio"] for p in cobrados)))
        k3.metric("Ticket promedio", C.dinero(sum(p["precio"] for p in cobrados) / len(cobrados)) if cobrados else "$0")

        with st.expander(f"📜 Historial de pedidos ({len(todos)})", expanded=bool(todos)):
            if todos:
                hist = pd.DataFrame([{
                    "#": p["id"], "Fecha": p["creado"][:16], "Mesa": p["mesa"], "Cliente": p["cliente"],
                    "Plato": p["plato"], "Ingredientes": ", ".join(p["ingredientes"]),
                    "Precio": C.dinero(p["precio"]), "Alergias": p["alergias"] or "-",
                    "Estado": p["estado"], "Indicación del chef": p["indicacion"] or "-",
                } for p in todos])
                st.dataframe(hist, hide_index=True, use_container_width=True)
            else:
                st.caption("Todavía no hay pedidos.")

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

    # ------------------------------------------------------------ platos (solo chef)
    if es_chef:
        with tabs[2]:
            inv_l = C.get_inventario()
            op_fijos = [i["nombre"] for i in inv_l if i["categoria"] == "Fijos"]
            op_prot = [i["nombre"] for i in inv_l if i["categoria"] == "Proteínas"]

            def form_plato(clave, original, spec):
                """Formulario de un plato. original=None → plato nuevo."""
                fijos_ops = sorted(set(op_fijos) | set(spec["fijos"]))
                prot_ops = sorted(set(op_prot) | set(spec["prot_solo"] or []))
                with st.form(f"form_{clave}", clear_on_submit=original is None):
                    nombre = st.text_input("Nombre del plato", value=original or "", max_chars=40)
                    fijos = st.multiselect("Ingredientes fijos (siempre lleva)", fijos_ops, default=spec["fijos"])
                    prot = st.multiselect("Proteínas permitidas (vacío = cualquiera)", prot_ops,
                                          default=spec["prot_solo"] or [])
                    base = st.checkbox("Lleva base (arroz, papa, yuca…)", value=spec["base"])
                    d1, d2, d3 = st.columns(3)
                    veg = d1.number_input("Vegetales", 0, 4, int(spec["veg"]))
                    salsa = d2.number_input("Salsas", 0, 3, int(spec["salsa"]))
                    comp = d3.number_input("Complementos", 0, 2, int(spec["comp"]))
                    activo = st.checkbox("Visible para los clientes", value=spec.get("activo", True))
                    ok = st.form_submit_button("Guardar plato" if original else "Agregar plato",
                                               type="primary", use_container_width=True)
                if ok:
                    err = C.guardar_plato(original, nombre, fijos, prot, base, veg, salsa, comp, activo)
                    if err:
                        st.error(err)
                    else:
                        listo(f"Plato «{nombre.strip().upper()}» " + ("guardado." if original else "agregado al menú."))

            st.markdown("**Agregar plato nuevo**")
            with st.expander("➕ Nuevo plato"):
                form_plato("nuevo", None, dict(fijos=[], prot_solo=None, base=False, veg=2, salsa=1, comp=1, activo=True))

            platos = C.get_tipos(solo_activos=False)
            st.markdown(f"**Platos del menú ({len(platos)})**")
            st.caption("Cambia el nombre o la receta base. Los pedidos ya hechos conservan el nombre que tenían.")
            for nom, spec in platos.items():
                with st.expander(nom + ("" if spec["activo"] else "  · oculto")):
                    form_plato(f"pl_{nom}", nom, spec)
                    conf = st.checkbox("Confirmo que quiero eliminarlo", key=f"cf_{nom}")
                    if st.button("🗑️ Eliminar plato", key=f"del_{nom}", disabled=not conf):
                        err = C.eliminar_plato(nom)
                        if err:
                            st.error(err)
                        else:
                            listo(f"Plato «{nom}» eliminado.")

            st.divider()
            with st.expander("➕ Ingrediente nuevo (para usarlo en los platos)"):
                with st.form("form_ing", clear_on_submit=True):
                    n_ing = st.text_input("Nombre del ingrediente", max_chars=40)
                    cat = st.selectbox("Categoría", C.CATEGORIAS,
                                       help="«Fijos» son los que definen el plato (pan, tortilla, pasta…).")
                    i1, i2, i3 = st.columns(3)
                    costo = i1.number_input("Costo por porción (COP)", 0, 100000, 1000, step=100)
                    stock = i2.number_input("Stock (porciones)", 0, 1000, 20)
                    dias = i3.number_input("Días para vencer", 0, 365, 5)
                    sab = st.multiselect("Sabores", C.SABORES)
                    ale = st.multiselect("Alérgenos que contiene", C.ALERGENOS)
                    if st.form_submit_button("Agregar ingrediente", type="primary", use_container_width=True):
                        err = C.agregar_ingrediente(n_ing, cat, costo, stock, dias, sab, ale)
                        if err:
                            st.error(err)
                        else:
                            listo(f"Ingrediente «{n_ing.strip()}» agregado.")

    # ------------------------------------------------------------ usuarios (solo chef)
        with tabs[3]:
            usuarios = C.listar_usuarios()
            st.markdown("**Quién puede entrar**")
            st.dataframe(pd.DataFrame([{"Usuario": u["usuario"], "Rol": C.ROLES[u["rol"]]} for u in usuarios]),
                         hide_index=True, use_container_width=True)

            with st.expander("➕ Crear usuario", expanded=len(usuarios) == 1):
                with st.form("form_user", clear_on_submit=True):
                    nu = st.text_input("Usuario", max_chars=30)
                    nc = st.text_input("Contraseña", type="password")
                    nr = st.selectbox("Rol", list(C.ROLES), format_func=C.ROLES.get)
                    if st.form_submit_button("Crear usuario", type="primary", use_container_width=True):
                        err = C.crear_usuario(nu, nc, nr)
                        if err:
                            st.error(err)
                        else:
                            listo(f"Usuario «{nu.strip()}» creado.")

            with st.expander("✏️ Editar o eliminar usuario"):
                sel = st.selectbox("Usuario", [u["usuario"] for u in usuarios], key="u_sel")
                rol_sel = next(u["rol"] for u in usuarios if u["usuario"] == sel)
                e1, e2 = st.columns([3, 1])
                nueva = e1.text_input("Nueva contraseña", type="password", key=f"u_pw_{sel}")
                e2.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                if e2.button("Cambiar", key=f"u_pwb_{sel}", use_container_width=True):
                    err = C.cambiar_clave(sel, nueva)
                    if err:
                        st.error(err)
                    else:
                        listo(f"Contraseña de «{sel}» actualizada.")
                r1, r2 = st.columns([3, 1])
                nuevo_rol = r1.selectbox("Rol", list(C.ROLES), format_func=C.ROLES.get,
                                         index=list(C.ROLES).index(rol_sel), key=f"u_rol_{sel}")
                r2.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                if r2.button("Aplicar", key=f"u_rolb_{sel}", use_container_width=True, disabled=nuevo_rol == rol_sel):
                    err = C.cambiar_rol(sel, nuevo_rol)
                    if err:
                        st.error(err)
                    else:
                        listo(f"Rol de «{sel}» actualizado.")
                if sel.lower() == yo.lower():
                    st.caption("No puedes eliminar tu propio usuario mientras tienes la sesión abierta.")
                else:
                    conf = st.checkbox("Confirmo que quiero eliminar este usuario", key=f"u_cf_{sel}")
                    if st.button("🗑️ Eliminar usuario", key=f"u_del_{sel}", disabled=not conf):
                        err = C.eliminar_usuario(sel)
                        if err:
                            st.error(err)
                        else:
                            listo(f"Usuario «{sel}» eliminado.")

    # ------------------------------------------------------------ ajustes
    with tab_a:
        st.markdown("**Mi contraseña**")
        with st.form("form_mi_clave", clear_on_submit=True):
            actual_pw = st.text_input("Contraseña actual", type="password")
            nueva_pw = st.text_input("Nueva contraseña", type="password")
            repite_pw = st.text_input("Repite la nueva contraseña", type="password")
            if st.form_submit_button("Cambiar mi contraseña", type="primary"):
                if not C.verificar_login(yo, actual_pw):
                    st.error("La contraseña actual no es correcta.")
                elif nueva_pw != repite_pw:
                    st.error("Las contraseñas nuevas no coinciden.")
                else:
                    err = C.cambiar_clave(yo, nueva_pw)
                    if err:
                        st.error(err)
                    else:
                        listo("Tu contraseña fue actualizada.")

        if es_chef:
            st.divider()
            st.markdown("**WhatsApp**")
            tels = st.text_area("Números que reciben los pedidos (uno por línea)", value="\n".join(C.get_telefonos()), height=110)
            if st.button("Guardar números", type="primary"):
                C.set_telefonos(tels)
                st.success("Números guardados.")
            if C.auto_activo():
                st.success("Envío automático por WhatsApp activo (Twilio).")
            else:
                st.info("Envío automático apagado: el cliente manda el pedido con los botones de WhatsApp. "
                        "Para activarlo, mira INSTRUCCIONES.md.")
            st.divider()
            if st.button("🧪 Crear pedido de prueba"):
                catalogo = list(C.get_tipos())
                tipo = "SALCHIPAPA CYBER" if "SALCHIPAPA CYBER" in catalogo else "Sorpréndeme"
                p, _ = C.generar(dict(presupuesto=30000, tipo=tipo, favoritos=[], evitar=[], sabores=["ahumado"],
                                      picante=1, porcion="Normal", alergias=["huevo"], vegetariano=False))
                if p:
                    C.crear_pedido("7", "Cliente demo", "", p[0], ["huevo"], "Pedido de prueba", 30000)
                    st.success("Pedido de prueba creado. Míralo en Comandas.")
