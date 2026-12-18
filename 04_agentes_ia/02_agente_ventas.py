import json
import logging
import sys
from pathlib import Path
import pandas as pd
import anthropic
from dotenv import load_dotenv
import requests

sys.path.append(str(Path(__file__).resolve().parent.parent / "03_odoo"))
from odoo_cliente import leer_todo, many2one_a_columnas

load_dotenv()
log = logging.getLogger(__name__)
client = anthropic.Anthropic()
MAX_VUELTAS = 5
MODELO = "claude-haiku-5-5"
SISTEMA = (
    "Sos un asistente de ventas que consulta datos reales de Odoo. "
    "Respondé en español rioplatense y usá siempre las herramientas para obtener cifras: nunca inventes números."
)

def resumen_ventas(agrupar_por, cliente = None, vendedor = None):
    """Devuelve Cantidad de pedidos confirmados y total sin impuestos de un cliente en particular o de un vendedor en particular o de un producto en particular, agrupando por cliente, vendedor o producto según corresponda."""

    dominio = [
        ["display_type", "=", False],
        ["state", "=", "sale"],
    ]

    dominio += [["order_partner_id.name", "ilike", cliente]] if cliente is not None else []
    dominio += [["salesman_id.name", "ilike", vendedor]] if vendedor is not None else []

    lineas = leer_todo(
        "sale.order.line", 
        dominio,
        ["order_id","order_partner_id","salesman_id","product_id","product_uom_qty","price_unit","price_subtotal"],
    )

    if not lineas:
        return {
            "agrupado_por": agrupar_por,
            "filtros": {"cliente": cliente, "vendedor": vendedor},
            "grupos": [],
        }    

    df_ventas = pd.DataFrame(lineas)
    df_ventas = many2one_a_columnas(df_ventas, "order_partner_id", "cliente")
    df_ventas = many2one_a_columnas(df_ventas, "salesman_id", "vendedor")
    df_ventas = many2one_a_columnas(df_ventas, "product_id", "producto")
    df_ventas = many2one_a_columnas(df_ventas, "order_id", "pedido")
   
    df_ventas = (
            df_ventas.groupby(agrupar_por)
            .agg(cantidad_pedidos=("pedido", "nunique"), unidades=("product_uom_qty", "sum"), total_sin_impuestos=("price_subtotal", "sum"))
        ).reset_index().rename(columns={agrupar_por: "grupo"})
   


    ventas = df_ventas.to_dict(orient="records")
    
    print(ventas)

    return {
    "agrupado_por": agrupar_por,
    "filtros": {"cliente": cliente, "vendedor": vendedor},
    "grupos": ventas
    
}
    
    


def productos_mas_vendidos(limite = 5):
    """productos con mayor total vendido sin impuestos, limitado a los primeros 'limite' productos."""
    productos = leer_todo(
        "sale.order.line", [["display_type", "=", False], ["order_id.state", "=", "sale"]], 
        ["product_id", "product_uom_qty", "price_subtotal"])

    df_productos = pd.DataFrame(productos)

    df_productos = many2one_a_columnas(df_productos, "product_id", "producto")

  
    df_productos = (
                    df_productos.groupby("producto_id")
                    .agg(producto=("producto", "first"), unidades=("product_uom_qty", "sum"), total_sin_impuestos=("price_subtotal", "sum"))
                    .sort_values("total_sin_impuestos", ascending=False)
    )

    productos = df_productos.head(limite).reset_index().to_dict(orient="records")

    return {
        "productos": productos
    }

HERRAMIENTAS = [
   
    {
        "name": "productos_mas_vendidos",
        "description": (
            "Devuelve una lista de productos con mayor total vendido sin impuestos, limitado a los primeros 'limite' productos. "
            "Usala cuando pregunten cuáles son los productos más vendidos."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "limite": {"type": "integer", "description": "Número de productos a devolver"},
            }
        },
    },
    {
        "name": "resumen_ventas",
        "description": (
            "Devuelve la cantidad de pedidos confirmados y el total vendido sin impuestos de un cliente en particular o de un vendedor en particular o de un producto en particular, agrupando por cliente, vendedor o producto según corresponda. "
            "Usala cuando pregunten cuánto vendió un vendedor a un cliente, o cuánto vendió un vendedor a un cliente en particular, o cuánto vendió un vendedor a todos los clientes, o cuánto vendió un cliente a todos los vendedores, o cuánto vendió un producto en particular, o cuánto vendió un producto a un cliente en particular."
        ),
        "input_schema": {
        "type": "object",
        "properties": {
            "agrupar_por": {
                "type": "string",
                "enum": ["cliente", "vendedor", "producto"],
                "description": "Dimensión por la que se agrupan las ventas",
            },
            "cliente": {"type": "string", "description": "Filtro opcional: nombre o parte del nombre del cliente"},
            "vendedor": {"type": "string", "description": "Filtro opcional: nombre o parte del nombre del vendedor"},
        },
        "required": ["agrupar_por"],
        },
    },
    
   

]

EJECUTORES = {
              "productos_mas_vendidos": productos_mas_vendidos,
              "resumen_ventas": resumen_ventas
              }


def preguntar(pregunta):
    """Ejecuta el bucle del agente hasta obtener una respuesta final."""
    print(f"Pregunta: {pregunta}")
    conversacion = [{"role": "user", "content": pregunta}]
    for vuelta in range(MAX_VUELTAS):
        r = client.messages.create(
            model=MODELO, max_tokens=1000, system=SISTEMA,
            tools=HERRAMIENTAS, messages=conversacion,
        )
        conversacion.append({"role": "assistant", "content": r.content})

        if r.stop_reason != "tool_use":
            break

        resultados = []
        for bloque in r.content:
            if bloque.type == "tool_use":
                log.info("Herramienta %s con %s", bloque.name, bloque.input)
                try:
                    resultado = EJECUTORES[bloque.name](**bloque.input)
                    contenido = json.dumps(resultado, ensure_ascii=False)
                    es_error = False
                except requests.exceptions.ConnectionError:
                    log.exception("No se pudo conectar con Odoo en %s", bloque.name)
                    contenido = "No se pudo conectar con el sistema de ventas. Puede estar fuera de servicio."
                    es_error = True
                except Exception:
                    log.exception("Falló la herramienta %s", bloque.name)
                    contenido = "Ocurrió un error interno al consultar los datos."
                    es_error = True

                resultados.append({
                    "type": "tool_result",
                    "tool_use_id": bloque.id,
                    "content": contenido,
                    "is_error": es_error,
                })
        conversacion.append({"role": "user", "content": resultados})
    else:
        raise RuntimeError(f"El agente no terminó en {MAX_VUELTAS} vueltas")

    if r.stop_reason == "max_tokens":
        raise RuntimeError("La respuesta se cortó por max_tokens")

    return "".join(b.text for b in r.content if b.type == "text")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    #print(resumen_ventas("cliente", None, None))

    if 1:

        print(preguntar("Cuantos clientes con pedidos, hay?"))
        print("")
        print(preguntar("¿Cuánto vendió Marc Demo a Gemini?"))
        print("")
        print(preguntar("Qué vendió Marc Demo a Gemini?"))
        print("")
        print(preguntar("¿Cuánto vendió Marc Demo a Joel Willis?"))
        print("")
        print(preguntar("A Quièn  vendió Marc Demo?"))
        print("")
        print(preguntar("¿Cuáles son los 3 productos que más vendimos?"))
        print("")
        print(preguntar("¿Qué vendedor le vendió más a Gemini?"))
        print("")
        print(preguntar("Cuantos vendedores hay?"))
        print("")
   
