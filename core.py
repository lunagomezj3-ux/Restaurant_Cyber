"""Núcleo del simulador: inventario, IA de platos, pedidos, WhatsApp y red."""
import json
import math
import os
import random
import socket
import sqlite3
import time
import urllib.parse
from contextlib import closing
from datetime import datetime

RESTAURANTE = "NEXUS KITCHEN"   # cambia aquí el nombre del restaurante
ASISTENTE = "NYX"               # nombre del asistente virtual humanoide
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "restaurante.db")

MARKUP = 2.3        # precio de venta = (costo + preparación) x MARKUP
PREPARACION = 2000  # costo fijo por plato (gas, empaque, mano de obra)

ALERGENOS = ["gluten", "lácteos", "huevo", "pescado", "frutos secos", "soya"]
CARNES = {"Pollo crocante", "Pollo desmechado", "Carne de res", "Cerdo ahumado", "Pescado"}
SABORES = ["dulce", "salado", "ácido", "picante", "ahumado"]
NIVELES_PICANTE = ["Sin picante", "Suave", "Medio", "Alto"]
PORCIONES = {"Pequeña": 0.85, "Normal": 1.0, "Grande": 1.3}
ESTADOS = ["Nuevo", "En preparación", "Listo", "Entregado", "Rechazado"]

# nombre, categoría, costo, stock (porciones), días para vencer, sabores, alérgenos
_INV = [
    ("Pollo crocante", "Proteínas", 4800, 30, 4, ["salado", "ahumado"], ["gluten"]),
    ("Pollo desmechado", "Proteínas", 4200, 30, 2, ["salado"], []),
    ("Carne de res", "Proteínas", 7200, 25, 3, ["ahumado", "salado"], []),
    ("Cerdo ahumado", "Proteínas", 6600, 20, 5, ["ahumado"], []),
    ("Pescado", "Proteínas", 7800, 15, 2, ["salado", "ácido"], ["pescado"]),
    ("Huevo", "Proteínas", 1800, 40, 6, ["salado"], ["huevo"]),
    ("Proteína vegetal", "Proteínas", 4600, 20, 7, ["salado", "ahumado"], ["soya"]),
    ("Arroz", "Bases", 1200, 60, 30, ["salado"], []),
    ("Papa criolla", "Bases", 1500, 40, 5, ["salado"], []),
    ("Yuca", "Bases", 1400, 40, 4, ["salado"], []),
    ("Plátano maduro", "Bases", 1300, 30, 2, ["dulce"], []),
    ("Tomate", "Vegetales y frutas", 700, 40, 3, ["ácido"], []),
    ("Zanahoria", "Vegetales y frutas", 600, 40, 6, ["dulce"], []),
    ("Cebolla caramelizada", "Vegetales y frutas", 800, 40, 5, ["dulce"], []),
    ("Lechuga", "Vegetales y frutas", 600, 40, 3, ["salado"], []),
    ("Chontaduro", "Vegetales y frutas", 1500, 25, 2, ["salado", "dulce"], []),
    ("Aguacate", "Vegetales y frutas", 1600, 25, 3, ["salado"], []),
    ("Piña", "Vegetales y frutas", 900, 30, 4, ["dulce", "ácido"], []),
    ("Jalapeño", "Vegetales y frutas", 600, 30, 8, ["picante"], []),
    ("Salsa ahumada", "Salsas", 800, 50, 15, ["ahumado"], []),
    ("Salsa cítrica de limón", "Salsas", 700, 50, 12, ["ácido"], []),
    ("BBQ neón", "Salsas", 800, 50, 15, ["dulce", "ahumado"], []),
    ("Salsa picante magenta", "Salsas", 700, 50, 20, ["picante"], []),
    ("Aderezo de la casa", "Salsas", 700, 50, 7, ["salado"], ["lácteos", "huevo"]),
    ("Queso fundido", "Complementos", 1500, 40, 6, ["salado"], ["lácteos"]),
    ("Semillas tostadas", "Complementos", 900, 40, 30, ["salado"], []),
    ("Crocantes de plátano", "Complementos", 1000, 40, 20, ["salado"], []),
    ("Maní tostado", "Complementos", 900, 40, 30, ["salado"], ["frutos secos"]),
    ("Pan brioche", "Fijos", 1800, 40, 3, [], ["gluten", "lácteos"]),
    ("Tortilla de maíz", "Fijos", 900, 60, 5, [], []),
    ("Tortilla de harina", "Fijos", 1000, 60, 5, [], ["gluten"]),
    ("Fideos de ramen", "Fijos", 1800, 40, 20, [], ["gluten", "huevo"]),
    ("Caldo especial", "Fijos", 1200, 40, 4, [], []),
    ("Pasta", "Fijos", 1700, 40, 30, [], ["gluten"]),
    ("Masa de pizza", "Fijos", 2000, 30, 2, [], ["gluten"]),
]

TIPOS = {
    "MATRIX BOWL": dict(fijos=[], base=True, veg=2, salsa=1, comp=1),
    "NEXUS BURGER": dict(fijos=["Pan brioche"], base=False, veg=2, salsa=1, comp=1),
    "NIGHT CITY TACOS": dict(fijos=["Tortilla de maíz"], base=False, veg=2, salsa=1, comp=1),
    "NEO RAMEN": dict(fijos=["Fideos de ramen", "Caldo especial"], base=False, veg=2, salsa=0, comp=1),
    "GLITCH PASTA": dict(fijos=["Pasta"], base=False, veg=2, salsa=1, comp=1),
    "CYBER BURRITO": dict(fijos=["Tortilla de harina"], base=True, veg=2, salsa=1, comp=1),
    "QUANTUM PIZZA": dict(fijos=["Masa de pizza"], base=False, veg=2, salsa=1, comp=1),
}
NIVELES = ["Económica", "Intermedia", "Especial"]
_A = ["Neón", "Glitch", "Cuántico", "Nebulosa", "Pixel", "Synth", "Neural", "Vortex", "Turbo", "Hacker"]
_B = ["Overdrive", "Protocol", "Reboot", "Pulse", "Zero", "Core", "Matrix", "Uplink", "Surge"]


# ----------------------------------------------------------------- base de datos
def _conn():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with closing(_conn()) as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS inventario(nombre TEXT PRIMARY KEY, categoria TEXT,
                costo INTEGER, stock INTEGER, dias INTEGER, sabores TEXT, alergenos TEXT);
            CREATE TABLE IF NOT EXISTS pedidos(id INTEGER PRIMARY KEY AUTOINCREMENT, mesa TEXT,
                cliente TEXT, tel_cliente TEXT, plato TEXT, tipo TEXT, ingredientes TEXT,
                precio INTEGER, alergias TEXT, notas TEXT, estado TEXT, indicacion TEXT, creado TEXT);
            CREATE TABLE IF NOT EXISTS config(clave TEXT PRIMARY KEY, valor TEXT);
            """
        )
        if c.execute("SELECT COUNT(*) FROM inventario").fetchone()[0] == 0:
            c.executemany(
                "INSERT INTO inventario VALUES (?,?,?,?,?,?,?)",
                [(n, cat, co, st, d, json.dumps(s, ensure_ascii=False), json.dumps(a, ensure_ascii=False))
                 for n, cat, co, st, d, s, a in _INV],
            )
        c.execute("INSERT OR IGNORE INTO config VALUES ('tel_chef','')")
        c.execute("INSERT OR IGNORE INTO config VALUES ('pin','1234')")
        c.commit()


def get_config(clave):
    with closing(_conn()) as c:
        r = c.execute("SELECT valor FROM config WHERE clave=?", (clave,)).fetchone()
    return r["valor"] if r else ""


def set_config(clave, valor):
    with closing(_conn()) as c:
        c.execute("INSERT OR REPLACE INTO config VALUES (?,?)", (clave, valor))
        c.commit()


def get_inventario():
    with closing(_conn()) as c:
        filas = c.execute("SELECT * FROM inventario ORDER BY categoria, nombre").fetchall()
    out = []
    for f in filas:
        d = dict(f)
        d["sabores"] = json.loads(d["sabores"])
        d["alergenos"] = json.loads(d["alergenos"])
        out.append(d)
    return out


def guardar_inventario(filas):
    """filas: lista de (nombre, stock, costo, dias)."""
    with closing(_conn()) as c:
        c.executemany("UPDATE inventario SET stock=?, costo=?, dias=? WHERE nombre=?",
                      [(int(s), int(co), int(d), n) for n, s, co, d in filas])
        c.commit()


def descontar(nombres):
    with closing(_conn()) as c:
        for n in nombres:
            c.execute("UPDATE inventario SET stock=MAX(stock-1,0) WHERE nombre=?", (n,))
        c.commit()


# ----------------------------------------------------------------- IA de platos
def _disponible(i, pref):
    if i["stock"] <= 0:
        return False
    if i["nombre"] in pref.get("evitar", []):
        return False
    if set(i["alergenos"]) & set(pref.get("alergias", [])):
        return False
    if pref.get("vegetariano") and i["nombre"] in CARNES:
        return False
    if pref.get("picante", 0) == 0 and "picante" in i["sabores"]:
        return False
    return True


def _puntaje(i, pref, peso_costo, rng):
    s = rng.random() * 1.5
    if i["nombre"] in pref.get("favoritos", []):
        s += 4
    sab = set(pref.get("sabores", []))
    if pref.get("picante", 0) > 0:
        sab.add("picante")
    s += 1.5 * len(sab & set(i["sabores"]))
    if i["dias"] <= 3:          # prioriza lo que está por vencer
        s += 1.5
    return s + peso_costo * i["costo"] / 1000


def precio_de(nombres, porcion="Normal"):
    inv = {i["nombre"]: i for i in get_inventario()}
    costo = sum(inv[n]["costo"] for n in nombres if n in inv)
    bruto = (costo + PREPARACION) * MARKUP * PORCIONES.get(porcion, 1.0)
    return int(math.ceil(bruto / 500.0) * 500)


def _armar(tipo, inv, pref, peso_costo, rng):
    spec = TIPOS[tipo]
    pool = [i for i in inv if _disponible(i, pref)]
    nombres_ok = {i["nombre"] for i in pool}
    if any(f not in nombres_ok for f in spec["fijos"]):
        return None

    def pick(cat, n):
        cand = [i for i in pool if i["categoria"] == cat]
        cand.sort(key=lambda i: -_puntaje(i, pref, peso_costo, rng))
        return [i["nombre"] for i in cand[:n]]

    prot = pick("Proteínas", 1)
    if not prot:
        return None
    ing = list(spec["fijos"]) + prot
    if spec["base"]:
        ing += pick("Bases", 1)
    ing += pick("Vegetales y frutas", spec["veg"])
    if spec["salsa"]:
        ing += pick("Salsas", spec["salsa"])
    if spec["comp"]:
        ing += pick("Complementos", spec["comp"])
    return ing


def generar(pref, semilla=None):
    """Devuelve (propuestas, avisos). pref: dict con las respuestas del cliente."""
    rng = random.Random(semilla if semilla is not None else time.time_ns())
    inv = get_inventario()
    avisos, props, vistos = [], [], set()
    elegido = pref.get("tipo", "Sorpréndeme")
    if elegido == "Sorpréndeme":
        tipos = rng.sample(list(TIPOS), 3)
    else:
        tipos = [elegido] * 3
    pesos = {0: -1.2, 1: 0.0, 2: 0.8}
    for k, tipo in enumerate(tipos):
        ing = None
        for intento in range(8):
            peso = pesos[k] if intento == 0 else (-3.0 if intento > 3 else -1.2)
            cand = _armar(tipo, inv, pref, peso, rng)
            if cand is None:
                break
            if precio_de(cand, pref.get("porcion", "Normal")) <= pref.get("presupuesto", 10**9):
                ing = cand
                break
        if ing is None:
            continue
        clave = (tipo, tuple(sorted(ing)))
        if clave in vistos:
            continue
        vistos.add(clave)
        props.append(dict(
            tipo=tipo,
            nivel=NIVELES[k],
            nombre=f"{tipo} «{rng.choice(_A)} {rng.choice(_B)}»",
            ingredientes=ing,
            precio=precio_de(ing, pref.get("porcion", "Normal")),
        ))
    props.sort(key=lambda x: x["precio"])
    etiquetas = {1: ["Sugerida"], 2: ["Económica", "Especial"], 3: NIVELES}[len(props)] if props else []
    for p, e in zip(props, etiquetas):
        p["nivel"] = e
    if not props:
        if elegido != "Sorpréndeme" and _armar(elegido, inv, pref, -3.0, rng) is None:
            avisos.append(f"{elegido} no se puede preparar con tus restricciones o con el inventario actual. Prueba otro tipo de plato.")
        else:
            avisos.append("Con ese presupuesto no alcanza para un plato completo. Sube el presupuesto o baja el tamaño de la porción.")
    return props, avisos


def opciones_cambio(categoria, pref):
    return [i["nombre"] for i in get_inventario() if i["categoria"] == categoria and _disponible(i, pref)]


def categoria_de(nombre):
    for i in get_inventario():
        if i["nombre"] == nombre:
            return i["categoria"]
    return ""


# ----------------------------------------------------------------- pedidos
def crear_pedido(mesa, cliente, tel, prop, alergias, notas):
    with closing(_conn()) as c:
        cur = c.execute(
            "INSERT INTO pedidos(mesa,cliente,tel_cliente,plato,tipo,ingredientes,precio,alergias,notas,estado,indicacion,creado)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (mesa, cliente, tel, prop["nombre"], prop["tipo"],
             json.dumps(prop["ingredientes"], ensure_ascii=False), prop["precio"],
             ", ".join(alergias), notas, "Nuevo", "", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        c.commit()
        return cur.lastrowid


def get_pedido(pid):
    with closing(_conn()) as c:
        r = c.execute("SELECT * FROM pedidos WHERE id=?", (pid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["ingredientes"] = json.loads(d["ingredientes"])
    return d


def listar_pedidos(solo_activos=True):
    with closing(_conn()) as c:
        if solo_activos:
            filas = c.execute("SELECT * FROM pedidos WHERE estado IN ('Nuevo','En preparación','Listo') ORDER BY id").fetchall()
        else:
            filas = c.execute("SELECT * FROM pedidos ORDER BY id DESC").fetchall()
    out = []
    for r in filas:
        d = dict(r)
        d["ingredientes"] = json.loads(d["ingredientes"])
        out.append(d)
    return out


def cambiar_estado(pid, estado, indicacion=None):
    p = get_pedido(pid)
    if not p:
        return
    with closing(_conn()) as c:
        if indicacion is not None:
            c.execute("UPDATE pedidos SET estado=?, indicacion=? WHERE id=?", (estado, indicacion, pid))
        else:
            c.execute("UPDATE pedidos SET estado=? WHERE id=?", (estado, pid))
        c.commit()
    if p["estado"] == "Nuevo" and estado == "En preparación":
        descontar(p["ingredientes"])   # el inventario baja cuando el chef acepta


def guardar_indicacion(pid, texto):
    with closing(_conn()) as c:
        c.execute("UPDATE pedidos SET indicacion=? WHERE id=?", (texto, pid))
        c.commit()


# ----------------------------------------------------------------- WhatsApp y red
def wa_link(tel, texto):
    n = "".join(ch for ch in (tel or "") if ch.isdigit())
    if len(n) == 10:          # número colombiano sin indicativo
        n = "57" + n
    return f"https://wa.me/{n}?text={urllib.parse.quote(texto)}"


def texto_para_chef(p):
    return (
        f"🌆 NUEVO PEDIDO #{p['id']} · Mesa {p['mesa']}\n"
        f"Cliente: {p['cliente']}\n"
        f"Plato: {p['plato']}\n"
        f"Ingredientes: {', '.join(p['ingredientes'])}\n"
        f"Alergias: {p['alergias'] or 'ninguna'}\n"
        f"Notas: {p['notas'] or '-'}\n"
        f"Total: {dinero(p['precio'])}"
    )


def texto_para_cliente(p, mensaje):
    return f"Hola {p['cliente']}, te escribe el chef de {RESTAURANTE} sobre tu pedido #{p['id']} ({p['plato']}): {mensaje}"


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        s.close()


def dinero(v):
    return "$" + f"{int(v):,}".replace(",", ".")


# ----------------------------------------------------------------- interfaz común
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;600;700&display=swap');
html, body, [class*="st-"], .stApp { font-family: 'Chakra Petch', 'Segoe UI', sans-serif; }
.stApp { background: radial-gradient(1200px 600px at 85% -10%, #2a0f4d 0%, transparent 60%),
                     radial-gradient(900px 500px at -10% 10%, #06284d 0%, transparent 55%), #07070f; }
h1, h2, h3 { letter-spacing: .02em; }
h1 { background: linear-gradient(90deg, #00b3ff, #b026ff 55%, #ff2bd6); -webkit-background-clip: text;
     -webkit-text-fill-color: transparent; font-weight: 700; }
.nyx { border: 1px solid #00b3ff66; border-left: 4px solid #00b3ff; background: #0b1226cc; padding: .8rem 1rem;
       border-radius: 2px 14px 2px 14px; box-shadow: 0 0 18px #00b3ff22; margin: .4rem 0 1rem; }
.nyx b { color: #00d5ff; }
.plato { border: 1px solid #b026ff88; background: linear-gradient(135deg, #14102a, #0c0c1c);
         padding: 1rem 1.1rem; border-radius: 2px 18px 2px 18px; margin: .6rem 0 .2rem;
         box-shadow: 0 0 22px #b026ff22; }
.plato.sel { border-color: #ff2bd6; box-shadow: 0 0 26px #ff2bd655; }
.plato .nivel { color: #00d5ff; font-size: .8rem; }
.plato .nom { font-size: 1.15rem; font-weight: 700; color: #fff; }
.plato .ing { color: #bfc3e6; font-size: .92rem; margin: .3rem 0; }
.plato .precio { color: #ff2bd6; font-weight: 700; font-size: 1.25rem; }
.pill { display:inline-block; padding:.1rem .6rem; border:1px solid #c0c4d8; color:#c0c4d8; border-radius:99px; font-size:.8rem; }
.pill.nuevo { border-color:#ff2bd6; color:#ff2bd6; } .pill.prep { border-color:#ffb020; color:#ffb020; }
.pill.listo { border-color:#27e0a3; color:#27e0a3; }
.stButton>button, .stLinkButton>a { border: 1px solid #b026ff; border-radius: 2px 12px 2px 12px; }
.stButton>button:hover, .stLinkButton>a:hover { border-color:#ff2bd6; box-shadow: 0 0 14px #ff2bd666; }
.stButton>button:focus-visible { outline: 2px solid #00d5ff; }
</style>
"""


def inject_css():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)


def panel_red():
    """Muestra la IP, las direcciones de cliente y chef y el QR."""
    import streamlit as st
    ip = ip_local()
    try:
        from streamlit import config
        puerto = config.get_option("server.port")
    except Exception:
        puerto = 8501
    url_cliente = f"http://{ip}:{puerto}"
    url_chef = f"http://{ip}:{puerto}/Chef"
    st.markdown(f"**IP del servidor:** `{ip}`")
    st.markdown(f"Cliente (mesa): `{url_cliente}`")
    st.markdown(f"Chef (otro teléfono): `{url_chef}`")
    try:
        import io
        import qrcode
        img = qrcode.make(url_cliente)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        st.image(buf.getvalue(), caption="QR de la mesa", width=180)
    except Exception:
        st.caption("Instala `qrcode[pil]` para ver el QR de la mesa.")
    st.caption("Los teléfonos deben estar en el mismo Wi-Fi que este computador.")
