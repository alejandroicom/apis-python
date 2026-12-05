
from odoo_cliente import llamar, leer_todo, many2one_a_columnas
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

dominio_empresas = [["is_company", "=", True], ["country_id.code", "=", "US"]]

empresas = llamar(
    "res.partner",
    "search_read",
    domain=dominio_empresas,
    fields=["name", "email", "city", "country_id", "is_company"],
    limit=5,
)

for e in empresas:
    print(e)

total = llamar("res.partner", "search_count", domain=dominio_empresas)
print("Total de empresas:", total)



dominio_pedidos =  [["state", "=", "sale"]]

pedidos = leer_todo(
    "sale.order",
    dominio_pedidos,
    ["name", "partner_id", "date_order", "amount_total", "state"],
    tamanio_pagina=5,
)
print("Pedidos confirmados:", len(pedidos))
print("Control:", llamar("sale.order", "search_count", domain=dominio_pedidos))
for p in pedidos[:3]:
    print(p)


df = pd.DataFrame(pedidos)

df = many2one_a_columnas(df, "partner_id", "cliente")

df["date_order"] = (
    pd.to_datetime(df["date_order"])
    .dt.tz_localize("UTC")
    .dt.tz_convert("America/Argentina/Buenos_Aires")
)

print(df)
