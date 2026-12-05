
import logging
from odoo_cliente import llamar, upsert_contacto
import pandas as pd


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


contacto_id, accion = upsert_contacto({
    "name": "Lalo Landa",
    "email": "prueba@ejemplo.com",
    "is_company": True,
    "city": "Salta",
    "vat": "20-12234567-6"
})


print("ID:", contacto_id, "Acción:", accion)

llamar("res.partner", "write", ids=[contacto_id], vals={"phone": "+54 351 423416"})
print("Teléfono Actualizado")

leido = llamar("res.partner", "read", ids=[contacto_id], fields=["name", "city", "phone"])
print("Leído:", leido)


existe = llamar("res.partner", "search_count", domain=[["id", "in", [contacto_id]]])
print("¿Sigue existiendo?", existe)