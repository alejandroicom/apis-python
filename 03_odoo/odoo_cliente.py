import logging
from dotenv import load_dotenv
import os
import requests


log = logging.getLogger(__name__)

load_dotenv()

URL = os.getenv("ODOO_URL")
API_KEY = os.getenv("ODOO_API_KEY")
DB = os.getenv("ODOO_DB")

faltantes = [n for n, v in {"ODOO_URL": URL, "ODOO_API_KEY": API_KEY, "ODOO_DB": DB}.items() if not v]
if faltantes:
    raise RuntimeError(f"Faltan variables en el .env: {', '.join(faltantes)}")

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {API_KEY}",
    "X-Odoo-Database": DB,
    "User-Agent": "apis-python-aprendizaje",
})


def llamar(modelo, metodo, **parametros): 
    """Llama a un método de Odoo y devuelve el resultado. Lanza excepción si hay error."""
    r = session.post(f"{URL}/json/2/{modelo}/{metodo}", json=parametros, timeout=30)
    if not r.ok:
        if r.status_code == 401:
            log.error("La API key de Odoo es inválida o venció: generá una nueva y actualizá ODOO_API_KEY")
        try:
            detalle = r.json().get("message", r.text)
        except requests.exceptions.JSONDecodeError:
            detalle = r.text
        log.error("Error en %s/%s (HTTP %s): %s", modelo, metodo, r.status_code, detalle)
    r.raise_for_status()
    return r.json()


def leer_todo(modelo, dominio, campos, tamanio_pagina=50):
    """Lee todos los registros que cumplen el dominio, paginando con offset."""
    resultados = []
    offset = 0
    while True:
        pagina = llamar(
            modelo, "search_read",
            domain=dominio, fields=campos,
            limit=tamanio_pagina, offset=offset, order="id",
        )
        resultados.extend(pagina)
        log.info("offset %d: %d registros", offset, len(pagina))
        if len(pagina) < tamanio_pagina:
            break
        offset += tamanio_pagina
        
    return resultados

def upsert_contacto(datos, clave="vat"):
    """Crea el contacto si no existe; si existe, lo actualiza. Devuelve (id, accion)."""
    existentes = llamar(
        "res.partner", "search",
        domain=[[clave, "=", datos[clave]]],
        limit=2,
    )
    if len(existentes) > 1:

        msg = f"Hay más de un contacto con {clave}={datos[clave]}"
        log.error(msg)
        raise ValueError(msg)
    if existentes:
        llamar("res.partner", "write", ids=existentes, vals=datos)
        return existentes[0], "actualizado"
    nuevo = llamar("res.partner", "create", vals_list=[datos])
    return nuevo[0], "creado"



def many2one_a_columnas(df, columna, prefijo):

    """Convierte una columna many2one en 2 columnas con el prefijo dado."""
    df = df.copy()
    df[f"{prefijo}_id"] = df[columna].apply(lambda x: x[0] if isinstance(x, list) else None).astype("Int64")
    df[prefijo] = df[columna].apply(lambda x: x[1] if isinstance(x, list) else None)
    df = df.drop(columns=columna)
    return df




