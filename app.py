"""Pantalla del CLIENTE: chat con VEKTRA desde el QR de la mesa."""
import streamlit as st

import core as C

st.set_page_config(page_title=f"{C.ASISTENTE} · {C.RESTAURANTE}", page_icon="🌆", layout="centered")
C.init_db()
C.inject_css(ancho=460, marco=True)

ss = st.session_state
for _k, _v in dict(paso=0, log=[], props=[], avisos=[], sel=None, pref={}, datos={},
                   pedido_id=None, auto=None).items():
    ss.setdefault(_k, _v)


def decir(t):
    ss.log.append(("v", t))


def yo(t):
    ss.log.append(("u", t))


def ir(n):
    ss.paso = n


with st.sidebar:
    with st.expander("📡 Conexión de red (IP)"):
        C.panel_red()


def indice_pasos():
    if ss.pedido_id:
        p = C.get_pedido(ss.pedido_id)
        return 3 if p and p["estado"] in ("En preparación", "Listo", "Entregado") else 2
    return 0 if ss.paso == 0 else 1


st.title(C.ASISTENTE)
st.markdown(f"<div class='sub'>La IA de {C.esc(C.RESTAURANTE)} · pedidos con IA y chef</div>", unsafe_allow_html=True)
st.markdown(C.pasos(indice_pasos()), unsafe_allow_html=True)
if ss.paso > 0:
    st.markdown("".join(C.burbuja(c, t) for c, t in ss.log), unsafe_allow_html=True)

# ------------------------------------------------------------------ 0 · QR
if ss.paso == 0:
    st.markdown(C.burbuja("v", f"Bienvenido a {C.RESTAURANTE}. Escanea el QR de tu mesa para empezar.") + C.qr_pixels(),
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    mesa = c1.selectbox("Mesa", [str(n) for n in range(1, 21)], index=3)
    nombre = c2.text_input("Tu nombre")
    tel = st.text_input("Tu WhatsApp (opcional, para que el chef te escriba)", placeholder="300 123 4567")
    if st.button("Escanear QR de la mesa", type="primary", use_container_width=True):
        if not nombre.strip():
            st.warning("Escribe tu nombre para que el chef sepa a quién llevar el plato.")
        else:
            ss.datos = dict(mesa=mesa, nombre=nombre.strip(), tel=tel.strip())
            decir(f"Hola {nombre.strip()}, soy {C.ASISTENTE}, la IA de {C.RESTAURANTE}. "
                  "Te voy a cuidar el pedido. ¿Tienes alguna alergia?")
            ir(1)
            st.rerun()

# ------------------------------------------------------------------ 1 · alergias y dieta
elif ss.paso == 1:
    al = st.pills("Alergias", C.ALERGENOS, selection_mode="multi", key="w_al") or []
    dieta = st.pills("Dieta", ["Como de todo", "Vegetariana"], selection_mode="single",
                     default="Como de todo", key="w_dieta") or "Como de todo"
    if st.button("Continuar", type="primary", use_container_width=True):
        ss.pref.update(alergias=list(al), vegetariano=(dieta == "Vegetariana"))
        yo("Alergias: " + ", ".join(al) if al else "Sin alergias")
        yo("Vegetariana" if dieta == "Vegetariana" else "Como de todo")
        decir("Anotado. ¿Cuánto quieres gastar por plato?")
        ir(2)
        st.rerun()

# ------------------------------------------------------------------ 2 · presupuesto
elif ss.paso == 2:
    pres = st.slider("Presupuesto por plato (COP)", 10000, 60000, 25000, step=1000, key="w_pres")
    c1, c2 = st.columns(2)
    porcion = c1.select_slider("Porción", list(C.PORCIONES), value="Normal", key="w_por")
    picante = c2.select_slider("Picante", C.NIVELES_PICANTE, key="w_pic")
    if st.button("Continuar", type="primary", use_container_width=True):
        ss.pref.update(presupuesto=int(pres), porcion=porcion, picante=C.NIVELES_PICANTE.index(picante))
        yo(f"Presupuesto por plato: {C.dinero(pres)}")
        decir("¿Qué se te antoja hoy?")
        ir(3)
        st.rerun()

# ------------------------------------------------------------------ 3 · gustos
elif ss.paso == 3:
    tipo = st.pills("Plato", ["Sorpréndeme"] + list(C.TIPOS), selection_mode="single",
                    default="Sorpréndeme", key="w_tipo") or "Sorpréndeme"
    sabores = st.pills("Sabores", C.SABORES, selection_mode="multi", key="w_sab") or []
    libres = [i["nombre"] for i in C.get_inventario() if i["categoria"] != "Fijos"]
    with st.expander("Más ajustes"):
        favoritos = st.multiselect("Ingredientes favoritos", libres, key="w_fav")
        evitar = st.multiselect("Ingredientes que quieres evitar", libres, key="w_evi")
    if st.button("Ver propuestas", type="primary", use_container_width=True):
        ss.pref.update(tipo=tipo, sabores=list(sabores), favoritos=list(favoritos), evitar=list(evitar))
        yo((tipo if tipo != "Sorpréndeme" else "Sorpréndeme") + (" · " + ", ".join(sabores) if sabores else ""))
        ss.props, ss.avisos = C.generar(ss.pref)
        ss.sel = None
        decir("Revisé tus datos y la despensa en vivo. Estas son mis propuestas:" if ss.props
              else "No encontré platos que cumplan tus restricciones y tu presupuesto. ¿Subimos un poco el presupuesto?")
        ir(4)
        st.rerun()

# ------------------------------------------------------------------ 4 · propuestas
elif ss.paso == 4:
    pref = ss.pref
    inv = {i["nombre"]: i for i in C.get_inventario()}
    for a in ss.avisos:
        st.warning(a)
    for idx, pr in enumerate(ss.props):
        ing = pr["ingredientes"]
        gusto = sorted({s for n in ing for s in inv[n]["sabores"] if s in pref.get("sabores", [])})
        frescos = [(n, inv[n]["dias"]) for n in ing if inv[n]["dias"] <= 2 and inv[n]["categoria"] != "Fijos"]
        li = ""
        if pref.get("alergias"):
            li += f"<li>Sin {C.esc(', '.join(pref['alergias']))}</li>"
        li += "<li>Dentro de tu presupuesto</li>"
        if gusto:
            li += f"<li>Va con tu gusto: {C.esc(', '.join(gusto))}</li>"
        for n, d in frescos:
            li += f"<li class='fr'>Usa {C.esc(n)} fresco que vence en {d} día{'s' if d != 1 else ''}</li>"
        sel = " sel" if ss.sel == idx else ""
        st.markdown(f"<div class='card{sel}'><b>{C.esc(pr['nombre'])}</b><span class='pr'>{C.dinero(pr['precio'])}</span>"
                    f"<p>{C.esc(', '.join(ing))}</p><ul>{li}</ul></div>", unsafe_allow_html=True)
        if st.button("✓ Elegido" if ss.sel == idx else "Pedir este", key=f"el{idx}", use_container_width=True):
            ss.sel = idx
            st.rerun()

    c1, c2 = st.columns(2)
    if ss.props and c1.button("🔄 Otras opciones", use_container_width=True):
        ss.props, ss.avisos = C.generar(pref)
        ss.sel = None
        st.rerun()
    if c2.button("✏️ Cambiar mis datos", use_container_width=True):
        ir(1)
        st.rerun()

    if ss.props and ss.sel is not None and ss.sel < len(ss.props):
        base = ss.props[ss.sel]
        fijos = list(C.TIPOS[base["tipo"]]["fijos"])
        ing = list(base["ingredientes"])
        with st.expander(f"Ajustar: {base['nombre']}", expanded=True):
            cat = lambda c: [n for n in ing if C.categoria_de(n) == c]
            op_prot = C.opciones_cambio("Proteínas", pref)
            prot_act = cat("Proteínas")[0]
            nueva_prot = st.selectbox("Proteína", op_prot, index=op_prot.index(prot_act) if prot_act in op_prot else 0)
            salsas_act = cat("Salsas")
            op_salsa = C.opciones_cambio("Salsas", pref)
            nuevas_salsas = st.multiselect("Salsas", op_salsa, default=[s for s in salsas_act if s in op_salsa])
            quitar = st.multiselect("Quitar ingredientes",
                                    [n for n in ing if n not in fijos and C.categoria_de(n) not in ("Proteínas", "Salsas")])
            queso_ok = "Queso fundido" in C.opciones_cambio("Complementos", pref) and "Queso fundido" not in ing
            extra_queso = st.checkbox("Agregar queso fundido") if queso_ok else False
            resto = [n for n in ing if n not in fijos and n not in quitar and C.categoria_de(n) not in ("Proteínas", "Salsas")]
            final = fijos + [nueva_prot] + resto + list(nuevas_salsas) + (["Queso fundido"] if extra_queso else [])
            precio = C.precio_de(final, pref.get("porcion", "Normal"))
            st.markdown(f"**Total: {C.dinero(precio)}**")
            if precio > pref["presupuesto"]:
                st.warning(f"Con estos cambios superas tu presupuesto de {C.dinero(pref['presupuesto'])}.")
            notas = st.text_area("Notas para el chef (opcional)")
            st.caption("El chef revisa tus alergias y los ingredientes antes de preparar el plato.")
            if st.button("🚀 Enviar a cocina", type="primary", use_container_width=True):
                pedido = dict(base, ingredientes=final, precio=precio)
                d = ss.datos
                pid = C.crear_pedido(d["mesa"], d["nombre"], d["tel"], pedido, pref.get("alergias", []),
                                     notas, pref["presupuesto"])
                ss.pedido_id = pid
                ss.auto = C.enviar_auto(C.texto_para_chef(C.get_pedido(pid)))
                yo("Quiero: " + base["nombre"])
                decir("Listo. Mandé tu comanda a la cocina. El chef la revisa antes de prepararla.")
                ir(5)
                st.rerun()
    elif ss.props:
        st.caption("Elige un plato para enviarlo a cocina.")

# ------------------------------------------------------------------ 5 · seguimiento
else:
    pid = ss.pedido_id
    if not pid:
        ir(4)
        st.rerun()

    @st.fragment(run_every=4)
    def seguimiento():
        p = C.get_pedido(pid)
        clase = {"Nuevo": "nuevo", "En preparación": "prep", "Listo": "listo", "Rechazado": "rech"}.get(p["estado"], "listo")
        st.markdown(f"Pedido #{p['id']}: <span class='pill {clase}'>{p['estado']}</span>", unsafe_allow_html=True)
        if p["indicacion"]:
            st.info(f"👨‍🍳 Chef: {p['indicacion']}")
        if p["estado"] == "Nuevo":
            st.caption("Esperando la verificación del chef…")
        elif p["estado"] == "En preparación":
            st.success("✔ El chef aprobó tu pedido y ya está en preparación.")
        elif p["estado"] == "Listo":
            st.success("Tu plato está listo. En un momento llega a tu mesa.")
        elif p["estado"] == "Entregado":
            st.success("Buen provecho.")
        elif p["estado"] == "Rechazado":
            st.error(f"⚠ El chef detectó trazas de {p['riesgo']} en una salsa." if p["riesgo"]
                     else "El chef no pudo preparar este plato.")
            if st.button("Ver otras opciones", key="otras", type="primary"):
                pref = ss.pref
                if p["riesgo"]:
                    salsas = {n for n in p["ingredientes"] if C.categoria_de(n) == "Salsas"}
                    pref["evitar"] = sorted(set(pref.get("evitar", [])) | salsas)
                    decir(f"⚠ El chef detectó trazas de {p['riesgo']} en una salsa. "
                          "Por seguridad te propongo otras opciones:")
                else:
                    decir("Te propongo otras opciones:")
                ss.props, ss.avisos = C.generar(pref)
                ss.sel = None
                ss.pedido_id = None
                ir(4)
                st.rerun(scope="app")

    seguimiento()

    p = C.get_pedido(pid)
    if p["estado"] != "Rechazado":
        st.markdown("**Avisar al chef por WhatsApp**")
        if ss.auto:
            st.caption(f"Enviado automáticamente a {ss.auto} número(s).")
        for t in C.get_telefonos():
            st.link_button(f"📲 {C.fmt_tel(t)}", C.wa_link(t, C.texto_para_chef(p)), use_container_width=True)
    st.markdown(C.html_despensa(set(p["ingredientes"]), limite=8), unsafe_allow_html=True)
    if st.button("➕ Pedir otro plato", use_container_width=True):
        ss.clear()
        st.rerun()
