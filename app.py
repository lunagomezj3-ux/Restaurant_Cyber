"""Pantalla del CLIENTE (la que abre el código QR de la mesa)."""
import streamlit as st

import core as C

st.set_page_config(page_title=f"{C.RESTAURANTE}", page_icon="🌆", layout="centered")
C.init_db()
C.inject_css()

ss = st.session_state
ss.setdefault("props", [])
ss.setdefault("avisos", [])
ss.setdefault("sel", None)
ss.setdefault("pref", {})
ss.setdefault("pedido_id", None)
ss.setdefault("datos", {})

with st.sidebar:
    with st.expander("📡 Conexión de red (IP)", expanded=False):
        C.panel_red()

st.title(C.RESTAURANTE)
st.markdown(
    f"<div class='nyx'><b>{C.ASISTENTE}</b> · asistente virtual<br>"
    "Bienvenido a la ciudad. Cuéntame qué se te antoja y la IA diseña tu plato con "
    "los ingredientes que hay hoy en la cocina. El chef lo revisa antes de prepararlo.</div>",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------ seguimiento del pedido
@st.fragment(run_every=5)
def seguimiento(pid):
    p = C.get_pedido(pid)
    if not p:
        return
    clase = {"Nuevo": "nuevo", "En preparación": "prep", "Listo": "listo"}.get(p["estado"], "")
    st.markdown(f"Estado de tu pedido #{p['id']}: <span class='pill {clase}'>{p['estado']}</span>",
                unsafe_allow_html=True)
    if p["indicacion"]:
        st.info(f"👨‍🍳 Chef: {p['indicacion']}")
    if p["estado"] == "Listo":
        st.success("Tu plato está listo. En un momento llega a tu mesa.")
    if p["estado"] == "Rechazado":
        st.error("El chef no pudo preparar este plato. Pide uno nuevo.")


if ss.pedido_id:
    p = C.get_pedido(ss.pedido_id)
    st.subheader("Pedido enviado a la cocina")
    st.markdown(
        f"<div class='plato sel'><div class='nom'>{p['plato']}</div>"
        f"<div class='ing'>{', '.join(p['ingredientes'])}</div>"
        f"<div class='precio'>{C.dinero(p['precio'])}</div></div>",
        unsafe_allow_html=True,
    )
    seguimiento(ss.pedido_id)
    tel_chef = C.get_config("tel_chef")
    if tel_chef:
        st.link_button("📲 Avisar al chef por WhatsApp", C.wa_link(tel_chef, C.texto_para_chef(p)))
    else:
        st.caption("El chef aún no configura su WhatsApp; el pedido le llega igual a su pantalla.")
    if st.button("➕ Pedir otro plato"):
        for k in ("props", "avisos", "sel", "pedido_id"):
            ss[k] = [] if k in ("props", "avisos") else None
        st.rerun()
    st.stop()

# ------------------------------------------------------------ 1. preferencias
inv = C.get_inventario()
nombres_libres = [i["nombre"] for i in inv if i["categoria"] != "Fijos"]

with st.form("preferencias"):
    st.subheader("1. Cuéntale a la IA")
    c1, c2 = st.columns(2)
    mesa = c1.selectbox("Mesa", [str(n) for n in range(1, 21)])
    nombre = c2.text_input("Tu nombre")
    tel = st.text_input("Tu WhatsApp (opcional, para que el chef te escriba)", placeholder="300 123 4567")
    presupuesto = st.number_input("Presupuesto máximo (COP)", min_value=5000, max_value=200000,
                                  value=25000, step=1000)
    tipo = st.selectbox("¿Qué quieres comer?", ["Sorpréndeme"] + list(C.TIPOS))
    favoritos = st.multiselect("Ingredientes favoritos", nombres_libres)
    evitar = st.multiselect("Ingredientes que quieres evitar", nombres_libres)
    sabores = st.multiselect("Sabores que te gustan", C.SABORES)
    picante = st.select_slider("Nivel de picante", C.NIVELES_PICANTE)
    porcion = st.select_slider("Tamaño de la porción", list(C.PORCIONES), value="Normal")
    alergias = st.multiselect("Alergias o restricciones", C.ALERGENOS)
    vegetariano = st.checkbox("Soy vegetariano")
    enviar = st.form_submit_button("⚡ Generar mis platos con IA", use_container_width=True)

if enviar:
    if not nombre.strip():
        st.warning("Escribe tu nombre para que el chef sepa a quién llevar el plato.")
    else:
        pref = dict(presupuesto=int(presupuesto), tipo=tipo, favoritos=favoritos, evitar=evitar,
                    sabores=sabores, picante=C.NIVELES_PICANTE.index(picante), porcion=porcion,
                    alergias=alergias, vegetariano=vegetariano)
        ss.pref = pref
        ss.datos = dict(mesa=mesa, nombre=nombre.strip(), tel=tel.strip())
        ss.props, ss.avisos = C.generar(pref)
        ss.sel = None

for a in ss.avisos:
    st.warning(a)

# ------------------------------------------------------------ 2. propuestas
if ss.props:
    st.subheader("2. Elige tu creación")
    for idx, pr in enumerate(ss.props):
        sel = " sel" if ss.sel == idx else ""
        st.markdown(
            f"<div class='plato{sel}'><div class='nivel'>{pr['nivel']}</div>"
            f"<div class='nom'>{pr['nombre']}</div>"
            f"<div class='ing'>{', '.join(pr['ingredientes'])}</div>"
            f"<div class='precio'>{C.dinero(pr['precio'])}</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("Elegir este plato" if ss.sel != idx else "✓ Elegido", key=f"el{idx}"):
            ss.sel = idx
            st.rerun()
    if st.button("🔄 Generar otras opciones"):
        ss.props, ss.avisos = C.generar(ss.pref)
        ss.sel = None
        st.rerun()

# ------------------------------------------------------------ 3. ajustes y confirmación
if ss.props and ss.sel is not None and ss.sel < len(ss.props):
    base = ss.props[ss.sel]
    pref = ss.pref
    st.subheader("3. Ajusta tu plato")
    fijos = set(C.TIPOS[base["tipo"]]["fijos"])
    ing = list(base["ingredientes"])

    def del_cat(cat):
        return [n for n in ing if C.categoria_de(n) == cat]

    prot_act = del_cat("Proteínas")[0]
    op_prot = C.opciones_cambio("Proteínas", pref)
    nueva_prot = st.selectbox("Proteína", op_prot,
                              index=op_prot.index(prot_act) if prot_act in op_prot else 0)
    salsa_act = del_cat("Salsas")
    op_salsa = ["Sin salsa"] + C.opciones_cambio("Salsas", pref)
    nueva_salsa = st.selectbox("Salsa", op_salsa,
                               index=op_salsa.index(salsa_act[0]) if salsa_act and salsa_act[0] in op_salsa else 0)
    quitar = st.multiselect("Quitar ingredientes",
                            [n for n in ing if n not in fijos and C.categoria_de(n) not in ("Proteínas", "Salsas")])
    queso_ok = "Queso fundido" in C.opciones_cambio("Complementos", pref) and "Queso fundido" not in ing
    extra_queso = st.checkbox("Agregar queso fundido") if queso_ok else False

    final = [n for n in ing if n not in quitar and C.categoria_de(n) not in ("Proteínas", "Salsas")]
    final = final[: len(list(fijos))] + [nueva_prot] + final[len(list(fijos)):]
    if nueva_salsa != "Sin salsa":
        final.append(nueva_salsa)
    if extra_queso:
        final.append("Queso fundido")
    precio = C.precio_de(final, pref.get("porcion", "Normal"))
    st.markdown(f"**Total: {C.dinero(precio)}**")
    if precio > pref["presupuesto"]:
        st.warning(f"Con estos cambios superas tu presupuesto de {C.dinero(pref['presupuesto'])}.")
    notas = st.text_area("Notas para el chef (opcional)")
    st.caption("El chef revisa tus alergias y los ingredientes antes de preparar el plato.")
    if st.button("🚀 Confirmar pedido", type="primary", use_container_width=True):
        pedido = dict(base, ingredientes=final, precio=precio)
        d = ss.datos
        ss.pedido_id = C.crear_pedido(d["mesa"], d["nombre"], d["tel"], pedido, pref.get("alergias", []), notas)
        st.rerun()
