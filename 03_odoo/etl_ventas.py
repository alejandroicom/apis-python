import logging
import pandas as pd
import sqlite3


from odoo_cliente import leer_todo, many2one_a_columnas

log = logging.getLogger(__name__)

CAMPOS_PEDIDOS = ["name", "partner_id", "user_id", "date_order", "amount_untaxed", "amount_total"]
CAMPOS_LINEAS = ["order_id", "product_id", "product_uom_qty", "price_unit", "price_subtotal"]


def extraer():
    """Trae de Odoo los pedidos confirmados y sus líneas de producto."""

    pedidos = leer_todo(
        "sale.order",
        [["state", "=", "sale"]],
        CAMPOS_PEDIDOS
    )
    log.info("Extraído un total de %s pedidos", len(pedidos))
    lineas = leer_todo(
        "sale.order.line",
        [["order_id.state", "=", "sale"], ["display_type", "=", False]],
        CAMPOS_LINEAS
    )
    log.info("Extraído un total de %s líneas", len(lineas))

    return pedidos, lineas

def transformar(pedidos, lineas):
    """Convierte los JSON crudos en DataFrames limpios."""
    df_pedidos = pd.DataFrame(pedidos).rename(columns={"id": "pedido_id"})
    df_pedidos = many2one_a_columnas(df_pedidos, "partner_id", "cliente")
    df_pedidos = many2one_a_columnas(df_pedidos, "user_id", "vendedor")
    df_pedidos["date_order"] = (
    pd.to_datetime(df_pedidos["date_order"],utc=True)

    .dt.tz_convert("America/Argentina/Buenos_Aires")
        .dt.tz_localize(None)
    )

    df_lineas = pd.DataFrame(lineas).rename(columns={"id": "linea_id"})
    df_lineas = many2one_a_columnas(df_lineas, "order_id", "pedido")
    df_lineas = many2one_a_columnas(df_lineas, "product_id", "producto")

    return df_pedidos, df_lineas
    
def validar(df_pedidos, df_lineas):
    """Comprueba que, en cada pedido, la suma de las líneas coincida con el total sin impuestos. Devuelve True si todo coincide."""
   
    totales = df_lineas.groupby("pedido_id")["price_subtotal"].sum().reset_index()
    totales = df_pedidos[["pedido_id", "name", "amount_untaxed"]].merge(totales, on="pedido_id", how="left").fillna({"price_subtotal": 0})
    totales["diferencia"] = totales["price_subtotal"] - totales["amount_untaxed"]

    log.debug("Totales por pedido:\n%s", totales)
    
    totales_diferencia = totales[totales["diferencia"].abs() > 0.01]

    for fila in totales_diferencia.itertuples():
        log.warning("Pedido %s: amount_untaxed=%s, suma de price_subtotal=%s, diferencia=%s",
                  fila.name, fila.amount_untaxed, fila.price_subtotal, fila.diferencia)
    

    log.info("Validación finalizada: Se validaron %d pedidos. %d pedidos con diferencia.", len(df_pedidos), len(totales_diferencia))

    
    return  totales_diferencia.empty


def cargar(df, ruta_db, tabla):
    """Guarda el DataFrame en una tabla SQLite."""
    with sqlite3.connect(ruta_db) as conn:
        df.to_sql(tabla, conn, if_exists="replace", index=False)
    log.info("Cargados %d registros en %s.%s", len(df), ruta_db, tabla)




def consultar(ruta_db, sql, params=None, parse_dates=None):
    """Ejecuta una consulta SQL y devuelve un DataFrame."""
    with sqlite3.connect(ruta_db) as conn:
        return pd.read_sql_query(sql, conn, parse_dates=parse_dates, params=params)