"""Núcleo del simulador: inventario, IA de platos, pedidos, usuarios y WhatsApp."""
import html
import hashlib
import hmac
import json
import math
import os
import random
import secrets
import sqlite3
import time
import urllib.parse
from contextlib import closing
from datetime import datetime

RESTAURANTE = "NIGHT CITY"   # cambia aquí el nombre del restaurante
ASISTENTE = "VEKTRA"            # nombre del asistente virtual
TELS_DEFAULT = ["3022017697", "3115178861", "3145859306"]  # WhatsApp que reciben los pedidos
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "restaurante.db")

MARKUP = 2.3        # precio de venta = (costo + preparación) x MARKUP
PREPARACION = 2000  # costo fijo por plato (gas, empaque, mano de obra)

ALERGENOS = ["gluten", "lácteos", "huevo", "pescado", "frutos secos", "soya"]
CARNES = {"Salchicha", "Chorizo", "Pollo crocante", "Pollo desmechado", "Carne de res", "Cerdo ahumado", "Pescado"}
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
    ("Salchicha", "Proteínas", 2500, 50, 4, ["salado", "ahumado"], []),
    ("Chorizo", "Proteínas", 3500, 30, 5, ["ahumado", "picante"], []),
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
    ("Salsa rosada", "Salsas", 700, 50, 6, ["salado", "dulce"], ["huevo"]),
    ("Salsa de piña", "Salsas", 700, 50, 10, ["dulce", "ácido"], []),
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
    ("Papa a la francesa", "Fijos", 1500, 60, 4, [], []),
]

_TIPOS_INICIALES = {   # platos que se cargan la primera vez; después se editan desde la app (Chef → Platos)
    "SALCHIPAPA CYBER": dict(fijos=["Papa a la francesa"], prot_solo=["Salchicha", "Chorizo", "Pollo crocante", "Cerdo ahumado", "Proteína vegetal"], base=False, veg=1, salsa=2, comp=1),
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
                precio INTEGER, alergias TEXT, notas TEXT, estado TEXT, indicacion TEXT, creado TEXT,
                presupuesto INTEGER DEFAULT 0, riesgo TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS config(clave TEXT PRIMARY KEY, valor TEXT);
            CREATE TABLE IF NOT EXISTS usuarios(usuario TEXT PRIMARY KEY COLLATE NOCASE, sal TEXT, clave TEXT, rol TEXT);
            CREATE TABLE IF NOT EXISTS platos(nombre TEXT PRIMARY KEY, fijos TEXT, prot_solo TEXT,
                base INTEGER, veg INTEGER, salsa INTEGER, comp INTEGER, activo INTEGER DEFAULT 1, orden INTEGER);
            """
        )
        cols = {r["name"] for r in c.execute("PRAGMA table_info(pedidos)")}
        if "presupuesto" not in cols:
            c.execute("ALTER TABLE pedidos ADD COLUMN presupuesto INTEGER DEFAULT 0")
        if "riesgo" not in cols:
            c.execute("ALTER TABLE pedidos ADD COLUMN riesgo TEXT DEFAULT ''")
        c.executemany(
            "INSERT OR IGNORE INTO inventario VALUES (?,?,?,?,?,?,?)",
            [(n, cat, co, st, d, json.dumps(sb, ensure_ascii=False), json.dumps(al, ensure_ascii=False))
             for n, cat, co, st, d, sb, al in _INV],
        )
        c.execute("INSERT OR IGNORE INTO config VALUES ('tel_chef','')")
        if not c.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone():     # usuario inicial: CHEF / 1234
            sal = secrets.token_hex(16)
            c.execute("INSERT INTO usuarios VALUES (?,?,?,?)", ("CHEF", sal, _hash("1234", sal), "chef"))
        if not c.execute("SELECT 1 FROM platos LIMIT 1").fetchone():       # solo se siembra si está vacía
            c.executemany(
                "INSERT INTO platos VALUES (?,?,?,?,?,?,?,1,?)",
                [(n, json.dumps(s["fijos"], ensure_ascii=False),
                  json.dumps(s["prot_solo"], ensure_ascii=False) if s.get("prot_solo") else "",
                  int(s["base"]), s["veg"], s["salsa"], s["comp"], k)
                 for k, (n, s) in enumerate(_TIPOS_INICIALES.items())])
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


# ----------------------------------------------------------------- platos del menú (editables)
CATEGORIAS = ["Proteínas", "Bases", "Vegetales y frutas", "Salsas", "Complementos", "Fijos"]


def get_tipos(solo_activos=True):
    """Dict nombre -> especificación, en el orden del menú."""
    with closing(_conn()) as c:
        filas = c.execute("SELECT * FROM platos" + (" WHERE activo=1" if solo_activos else "") +
                          " ORDER BY orden, rowid").fetchall()
    return {f["nombre"]: dict(fijos=json.loads(f["fijos"] or "[]"),
                              prot_solo=json.loads(f["prot_solo"]) if f["prot_solo"] else None,
                              base=bool(f["base"]), veg=f["veg"], salsa=f["salsa"], comp=f["comp"],
                              activo=bool(f["activo"]))
            for f in filas}


def guardar_plato(original, nombre, fijos, prot_solo, base, veg, salsa, comp, activo=True):
    """Crea un plato (original=None) o edita/renombra uno existente. Devuelve un texto de error o None."""
    nombre = " ".join((nombre or "").split()).upper()
    if not nombre:
        return "Escribe el nombre del plato."
    if len(nombre) > 40:
        return "El nombre es muy largo (máximo 40 letras)."
    if nombre.lower() == "sorpréndeme":
        return "Ese nombre está reservado."
    existentes = list(get_tipos(solo_activos=False))
    if any(n.lower() == nombre.lower() and n != original for n in existentes):
        return f"Ya existe un plato llamado {nombre}."
    if not activo and original and not any(n != original for n, s in get_tipos().items()):
        return "Debe quedar al menos un plato activo en el menú."
    vals = (nombre, json.dumps(list(fijos), ensure_ascii=False),
            json.dumps(list(prot_solo), ensure_ascii=False) if prot_solo else "",
            int(bool(base)), int(veg), int(salsa), int(comp), int(bool(activo)))
    with closing(_conn()) as c:
        if original is None:
            orden = (c.execute("SELECT COALESCE(MAX(orden),-1)+1 FROM platos").fetchone()[0])
            c.execute("INSERT INTO platos VALUES (?,?,?,?,?,?,?,?,?)", vals + (orden,))
        else:
            c.execute("UPDATE platos SET nombre=?, fijos=?, prot_solo=?, base=?, veg=?, salsa=?, comp=?, activo=? "
                      "WHERE nombre=?", vals + (original,))
        c.commit()
    return None


def eliminar_plato(nombre):
    if not any(n != nombre for n in get_tipos()):
        return "Debe quedar al menos un plato activo en el menú."
    with closing(_conn()) as c:
        c.execute("DELETE FROM platos WHERE nombre=?", (nombre,))
        c.commit()
    return None


def agregar_ingrediente(nombre, categoria, costo, stock, dias, sabores, alergenos):
    nombre = " ".join((nombre or "").split())
    if not nombre:
        return "Escribe el nombre del ingrediente."
    with closing(_conn()) as c:
        if any(r["nombre"].lower() == nombre.lower() for r in c.execute("SELECT nombre FROM inventario")):
            return f"Ya existe el ingrediente {nombre}."
        c.execute("INSERT INTO inventario VALUES (?,?,?,?,?,?,?)",
                  (nombre, categoria, int(costo), int(stock), int(dias),
                   json.dumps(list(sabores), ensure_ascii=False), json.dumps(list(alergenos), ensure_ascii=False)))
        c.commit()
    return None


# ----------------------------------------------------------------- usuarios
ROLES = {"chef": "Chef (acceso total)", "cocina": "Cocina (comandas y datos)"}


def _hash(clave, sal):
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), 120_000).hex()


def verificar_login(usuario, clave):
    """Devuelve {'usuario','rol'} si las credenciales son correctas, si no None."""
    with closing(_conn()) as c:
        r = c.execute("SELECT * FROM usuarios WHERE usuario=?", ((usuario or "").strip(),)).fetchone()
    sal = r["sal"] if r else "00" * 16
    ok = hmac.compare_digest(_hash(clave or "", sal), r["clave"] if r else "x")
    return {"usuario": r["usuario"], "rol": r["rol"]} if (r and ok) else None


def listar_usuarios():
    with closing(_conn()) as c:
        return [dict(r) for r in c.execute("SELECT usuario, rol FROM usuarios ORDER BY rol, usuario")]


def _validar_clave(clave):
    return "La contraseña debe tener al menos 4 caracteres." if len(clave or "") < 4 else None


def crear_usuario(usuario, clave, rol="cocina"):
    usuario = (usuario or "").strip()
    if not (3 <= len(usuario) <= 30) or not all(ch.isalnum() or ch in "_.-" for ch in usuario):
        return "El usuario debe tener 3 a 30 caracteres: letras, números, punto, guion o guion bajo."
    err = _validar_clave(clave)
    if err:
        return err
    if rol not in ROLES:
        return "Rol no válido."
    sal = secrets.token_hex(16)
    with closing(_conn()) as c:
        if c.execute("SELECT 1 FROM usuarios WHERE usuario=?", (usuario,)).fetchone():
            return f"El usuario {usuario} ya existe."
        c.execute("INSERT INTO usuarios VALUES (?,?,?,?)", (usuario, sal, _hash(clave, sal), rol))
        c.commit()
    return None


def cambiar_clave(usuario, clave):
    err = _validar_clave(clave)
    if err:
        return err
    sal = secrets.token_hex(16)
    with closing(_conn()) as c:
        c.execute("UPDATE usuarios SET sal=?, clave=? WHERE usuario=?", (sal, _hash(clave, sal), usuario))
        c.commit()
    return None


def _quedaria_sin_chef(c, usuario):
    return not c.execute("SELECT 1 FROM usuarios WHERE rol='chef' AND usuario<>?", (usuario,)).fetchone()


def cambiar_rol(usuario, rol):
    with closing(_conn()) as c:
        if rol != "chef" and _quedaria_sin_chef(c, usuario):
            return "Debe quedar al menos un usuario con rol Chef."
        c.execute("UPDATE usuarios SET rol=? WHERE usuario=?", (rol, usuario))
        c.commit()
    return None


def eliminar_usuario(usuario):
    with closing(_conn()) as c:
        if _quedaria_sin_chef(c, usuario):
            return "Debe quedar al menos un usuario con rol Chef."
        c.execute("DELETE FROM usuarios WHERE usuario=?", (usuario,))
        c.commit()
    return None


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


def _armar(spec, inv, pref, peso_costo, rng):
    pool = [i for i in inv if _disponible(i, pref)]
    nombres_ok = {i["nombre"] for i in pool}
    if any(f not in nombres_ok for f in spec["fijos"]):
        return None

    def pick(cat, n, solo=None):
        cand = [i for i in pool if i["categoria"] == cat and (solo is None or i["nombre"] in solo)]
        cand.sort(key=lambda i: -_puntaje(i, pref, peso_costo, rng))
        return [i["nombre"] for i in cand[:n]]

    prot = pick("Proteínas", 1, spec.get("prot_solo"))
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
    catalogo = get_tipos()
    if not catalogo:
        return [], ["No hay platos activos en el menú. El chef debe activar al menos uno."]
    elegido = pref.get("tipo", "Sorpréndeme")
    if elegido not in catalogo:        # "Sorpréndeme", o un plato que el chef acaba de renombrar o desactivar
        elegido = "Sorpréndeme"
    if elegido == "Sorpréndeme":
        nombres = list(catalogo)
        tipos = rng.sample(nombres, 3) if len(nombres) >= 3 else [rng.choice(nombres) for _ in range(3)]
    else:
        tipos = [elegido] * 3
    pesos = {0: -1.2, 1: 0.0, 2: 0.8}
    for k, tipo in enumerate(tipos):
        ing = None
        for intento in range(8):
            peso = pesos[k] if intento == 0 else (-3.0 if intento > 3 else -1.2)
            cand = _armar(catalogo[tipo], inv, pref, peso, rng)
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
        if elegido != "Sorpréndeme" and _armar(catalogo[elegido], inv, pref, -3.0, rng) is None:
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
def crear_pedido(mesa, cliente, tel, prop, alergias, notas, presupuesto=0):
    with closing(_conn()) as c:
        cur = c.execute(
            "INSERT INTO pedidos(mesa,cliente,tel_cliente,plato,tipo,ingredientes,precio,alergias,notas,"
            "estado,indicacion,creado,presupuesto,riesgo) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (mesa, cliente, tel, prop["nombre"], prop["tipo"],
             json.dumps(prop["ingredientes"], ensure_ascii=False), prop["precio"],
             ", ".join(alergias), notas, "Nuevo", "", datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             int(presupuesto), ""),
        )
        c.commit()
        return cur.lastrowid


def set_riesgo(pid, alergia):
    with closing(_conn()) as c:
        c.execute("UPDATE pedidos SET riesgo=? WHERE id=?", (alergia, pid))
        c.commit()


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


def dinero(v):
    return "$" + f"{int(v):,}".replace(",", ".")


# ----------------------------------------------------------------- WhatsApp: números y envío
def esc(t):
    return html.escape(str(t if t is not None else ""))


def _num(t):
    n = "".join(ch for ch in str(t) if ch.isdigit())
    return "57" + n if len(n) == 10 else n


def fmt_tel(t):
    n = "".join(ch for ch in str(t) if ch.isdigit())[-10:]
    return f"{n[:3]} {n[3:6]} {n[6:]}" if len(n) == 10 else str(t)


def get_telefonos():
    crudo = get_config("tel_chef").replace(";", ",").replace("\n", ",")
    lista = ["".join(ch for ch in x if ch.isdigit()) for x in crudo.split(",")]
    lista = [x for x in lista if len(x) >= 10]
    return lista or list(TELS_DEFAULT)


def set_telefonos(texto):
    lista = ["".join(ch for ch in x if ch.isdigit()) for x in texto.replace(";", ",").replace("\n", ",").split(",")]
    set_config("tel_chef", ",".join(x for x in lista if len(x) >= 10))


def auto_activo():
    return all(os.environ.get(k) for k in ("TWILIO_SID", "TWILIO_TOKEN", "TWILIO_FROM"))


def enviar_auto(texto):
    """Envío automático por Twilio (opcional). Devuelve cuántos mensajes salieron, o None si está apagado."""
    if not auto_activo():
        return None
    import base64
    import urllib.request
    sid, tok, de = os.environ["TWILIO_SID"], os.environ["TWILIO_TOKEN"], os.environ["TWILIO_FROM"]
    ok = 0
    for t in get_telefonos():
        datos = urllib.parse.urlencode({"From": "whatsapp:" + de, "To": "whatsapp:+" + _num(t), "Body": texto}).encode()
        req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=datos)
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{tok}".encode()).decode())
        try:
            urllib.request.urlopen(req, timeout=10)
            ok += 1
        except Exception:
            pass
    return ok


# ----------------------------------------------------------------- verificación del chef
def alergenos_de(ingredientes):
    inv = {i["nombre"]: i for i in get_inventario()}
    out = set()
    for n in ingredientes:
        out |= set(inv.get(n, {}).get("alergenos", []))
    return out


def verificar(p):
    """Lista de (ok, texto) con las revisiones que hace el chef."""
    alergias = {a.strip() for a in (p.get("alergias") or "").split(",") if a.strip()}
    choque = alergenos_de(p["ingredientes"]) & alergias
    if p.get("riesgo"):
        r1 = (False, f"Riesgo: traza de {p['riesgo']} en la salsa")
    elif choque:
        r1 = (False, "Contiene " + ", ".join(sorted(choque)))
    else:
        r1 = (True, "Alérgenos del plato sin coincidencias con el cliente")
    inv = {i["nombre"]: i for i in get_inventario()}
    faltan = [n for n in p["ingredientes"] if inv.get(n, {}).get("stock", 0) <= 0]
    r2 = (False, "Sin stock: " + ", ".join(faltan)) if faltan and p["estado"] == "Nuevo" else (True, "Ingredientes disponibles en despensa")
    pres = p.get("presupuesto") or 0
    if pres and p["precio"] > pres:
        r3 = (False, f"Precio {dinero(p['precio'])} supera el presupuesto {dinero(pres)}")
    else:
        r3 = (True, f"Precio {dinero(p['precio'])} dentro del presupuesto" + (f" {dinero(pres)}" if pres else ""))
    return [r1, r2, r3]


# ----------------------------------------------------------------- piezas visuales
def burbuja(quien, texto):
    return f"<div class='b {quien}'>{esc(texto)}</div>"


def pasos(actual):
    nombres = ["1 · Escanea el QR", "2 · Vektra propone", "3 · El chef verifica", "4 · Cocina despacha"]
    cls = lambda i: "done" if i < actual else ("on" if i == actual else "")
    return "<div class='steps'>" + "".join(f"<span class='{cls(i)}'>{t}</span>" for i, t in enumerate(nombres)) + "</div>"


def qr_pixels():
    celdas = "".join("<i class='%s'></i>" % ("o" if (i * 7 + (i >> 3) * 3) % 5 < 2 else "") for i in range(81))
    return f"<div class='qr'>{celdas}</div>"


def html_despensa(resaltar=(), limite=12):
    inv = [i for i in get_inventario() if i["categoria"] != "Fijos" and i["stock"] > 0]
    inv.sort(key=lambda i: i["dias"])
    filas = []
    for i in inv[:limite]:
        d = i["dias"]
        color = "var(--or)" if d <= 2 else "var(--gn)"
        clase = "row res" if i["nombre"] in resaltar else "row"
        plural = "s" if d != 1 else ""
        ancho = int(min(d, 7) / 7 * 100)
        filas.append(f"<div class='{clase}'><span class='n'>{esc(i['nombre'])}</span>"
                     f"<span class='bar'><i style='width:{ancho}%;background:{color}'></i></span>"
                     f"<span class='d'>{d} día{plural}</span></div>")
    return ("<div class='pn'><h2>DESPENSA EN VIVO · días para vencer</h2>" + "".join(filas) +
            "<div class='note' style='margin-top:6px'>Naranja: por vencer, Vektra lo ofrece primero. "
            "Borde magenta: reservado para el pedido activo.</div></div>")


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Rajdhani:wght@500;600&display=swap');
:root{--bg:#07060f;--pn:#100e22;--ink:#e8f6ff;--mut:#8fa3c4;--cy:#19f0ff;--mg:#ff2bd6;--or:#ff9a1f;--gn:#38ff9c;--rd:#ff4d6d}
.stApp, .stApp p, .stApp label, .stApp li, .stApp input, .stApp textarea, .stApp button, .stApp [data-testid="stMarkdownContainer"]
  { font-family: 'Rajdhani', system-ui, sans-serif; font-weight: 500; font-size: 1.05rem; }
.stApp { background: radial-gradient(ellipse at 15% 0, #1c1245, #07060f 60%) fixed; }
.block-container, [data-testid="stMainBlockContainer"] { max-width: __ANCHO__px !important; padding-top: 1.4rem !important; }
__MARCO__
h1, h2, h3 { font-family: 'Orbitron', sans-serif !important; }
h1 { font-weight: 800 !important; letter-spacing: .14em; color: var(--cy); text-shadow: 0 0 18px var(--cy); }
h2, h3 { color: var(--mg); font-weight: 600 !important; }
.sub { color: var(--mut); margin: -6px 0 12px; }
.steps { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px; }
.steps span { padding:5px 11px; border:1px solid #2a2860; border-radius:20px; color:var(--mut); font-size:.9rem; }
.steps span.on { border-color:var(--mg); color:var(--mg); box-shadow:0 0 12px rgba(255,43,214,.4); }
.steps span.done { border-color:var(--gn); color:var(--gn); }
.b { max-width:88%; padding:8px 12px; border-radius:14px; margin:6px 0; }
.b.v { background:#1b1840; border:1px solid var(--cy); margin-right:auto; }
.b.u { background:#3a0f36; border:1px solid var(--mg); margin-left:auto; }
.qr { margin:22px auto 14px; display:grid; grid-template-columns:repeat(9,16px); gap:2px; width:max-content; }
.qr i { width:16px; height:16px; background:var(--cy); } .qr i.o { background:transparent; }
.card { background:#14122b; border:1px solid var(--mg); border-radius:12px; padding:10px 12px; margin:10px 0 4px; }
.card.sel { box-shadow:0 0 22px rgba(255,43,214,.45); }
.card b { font-family:'Orbitron',sans-serif; font-weight:600; font-size:.95rem; color:var(--cy); }
.card .pr { float:right; color:var(--gn); font-weight:600; }
.card p { margin:4px 0; color:var(--ink); }
.card ul { margin:6px 0; padding-left:18px; color:var(--mut); font-size:.95rem; }
.card .fr { color:var(--or); }
.pn { background:var(--pn); border:1px solid #2a2860; border-radius:14px; padding:12px 14px; margin:12px 0; }
.pn h2 { font-size:.9rem !important; margin:0 0 8px; }
.pill { display:inline-block; padding:1px 10px; border-radius:12px; font-size:.85rem; border:1px solid var(--mut); color:var(--mut); }
.pill.nuevo { border-color:var(--mg); color:var(--mg); } .pill.prep { border-color:var(--or); color:var(--or); }
.pill.listo { border-color:var(--gn); color:var(--gn); } .pill.rech { border-color:var(--rd); color:var(--rd); }
.pill.al { border-color:var(--rd); color:var(--rd); margin-right:4px; }
.row { display:flex; align-items:center; gap:8px; margin:5px 0; padding:3px 6px; border-radius:6px; border:1px solid transparent; }
.row.res { border-color:var(--mg); background:rgba(255,43,214,.08); }
.row .n { width:130px; } .row .d { width:70px; text-align:right; font-size:.85rem; color:var(--mut); }
.row .bar { flex:1; height:8px; background:#1b1840; border-radius:4px; overflow:hidden; }
.row .bar i { display:block; height:100%; }
.ck { margin:3px 0; } .ck.ok { color:var(--gn); } .ck.no { color:var(--rd); }
.note { color:#b9c9e6; font-size:.9rem; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color:#b9c9e6 !important; opacity:1 !important; }
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid #2a2860; flex-wrap:wrap; }
.stTabs [data-baseweb="tab"] { background:#15132e; border:1px solid #2a2860; border-radius:10px 10px 0 0; padding:8px 14px; height:auto; }
.stTabs [data-baseweb="tab"] p, .stTabs [data-baseweb="tab"] span { color:#cfe3ff !important; font-weight:600; }
.stTabs [data-baseweb="tab"]:hover { border-color:var(--cy); }
.stTabs [aria-selected="true"] { background:#2a1040; border-color:var(--mg); box-shadow:0 0 14px rgba(255,43,214,.35); }
.stTabs [aria-selected="true"] p { color:#fff !important; text-shadow:0 0 10px var(--mg); }
.stTabs [data-baseweb="tab-highlight"] { background:var(--mg) !important; height:3px; }
.stTabs [data-baseweb="tab-border"] { background:transparent !important; }
.sec { display:flex; justify-content:space-between; align-items:center; margin:18px 0 6px; padding:8px 14px; border-radius:10px;
  font-family:'Orbitron',sans-serif; font-weight:600; letter-spacing:.08em; background:#15132e; border:1px solid; border-left-width:6px; }
.sec span { padding:0 12px; border-radius:12px; background:rgba(255,255,255,.1); }
.sec.sp { color:#ffd23f; border-color:#ffd23f; } .sec.ot { color:var(--cy); border-color:var(--cy); }
.stButton>button, .stLinkButton>a { background:#15132e; border:1px solid var(--mut); border-radius:8px; color:var(--ink); }
.stButton>button:hover, .stLinkButton>a:hover, .stButton>button:focus-visible { border-color:var(--cy); color:var(--cy); }
.stButton>button[kind="primary"] { border-color:var(--gn); color:var(--gn); background:#0f2a1e; }
</style>
"""

MARCO = """.block-container, [data-testid="stMainBlockContainer"] { background:#100e22; border:2px solid var(--cy);
  border-radius:28px; box-shadow:0 0 30px rgba(25,240,255,.25); margin-top:12px; padding-bottom:1.5rem !important; }"""


def inject_css(ancho=460, marco=False):
    import streamlit as st
    st.markdown(CSS.replace("__ANCHO__", str(ancho)).replace("__MARCO__", MARCO if marco else ""),
                unsafe_allow_html=True)
