import logging
import sys
import pandas as pd

from etl_ventas import extraer, transformar, validar, cargar ,consultar

log = logging.getLogger(__name__)

DB = "odoo.db"

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    pedidos, lineas = extraer()
    log.info("Pedidos: %s", len(pedidos))
    log.info("Líneas: %s", len(lineas))

    df_pedidos, df_lineas = transformar(pedidos, lineas )

    log.debug("Tipos de datos de pedidos:\n%s", df_pedidos.dtypes)
    log.debug("Pedidos:\n%s", df_pedidos.head())
    log.debug("Tipos de datos de líneas:\n%s", df_lineas.dtypes)
    log.debug("Líneas:\n%s", df_lineas.head())


    validation_ok = validar(df_pedidos, df_lineas)

    if not validation_ok:
        log.error("La validación de totales falló. Abortando la carga.")    
        sys.exit(1)
    else:
        log.info("La validación de totales fue exitosa. Procediendo a la carga.")

    cargar(df_pedidos, DB, "pedidos")
    cargar(df_lineas, DB, "lineas")


    #Reporte de ventas por cliente , por producto , por vendedor

    ventas_cliente = consultar(DB, """
    SELECT cliente , SUM(amount_untaxed) AS total_ventas
    FROM pedidos
    GROUP BY cliente 
    ORDER BY total_ventas DESC
""")

    ventas_producto = consultar(DB, """
    SELECT producto ,SUM(product_uom_qty) AS unidades, SUM(price_subtotal) AS total_ventas  
    FROM lineas
    GROUP BY producto
    ORDER BY total_ventas DESC
""")

    ventas_vendedor = consultar(DB, """
    SELECT vendedor , SUM(amount_untaxed) AS total_ventas   
    FROM pedidos
    GROUP BY vendedor
    ORDER BY total_ventas DESC
""")

    print("Ventas por cliente:")
    print(ventas_cliente)

    print("Ventas por producto:")
    print(ventas_producto)

    print("Ventas por vendedor:")
    print(ventas_vendedor)

    with pd.ExcelWriter("reporte_odoo.xlsx") as writer:
        ventas_cliente.to_excel(writer, sheet_name="Ventas por cliente", index=False)
        ventas_producto.to_excel(writer, sheet_name="Ventas por producto", index=False)
        ventas_vendedor.to_excel(writer, sheet_name="Ventas por vendedor", index=False)
    

    log.info("Reporte generado: reporte_odoo.xlsx")
