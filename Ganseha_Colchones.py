import streamlit as st
import pandas as pd
# ... (mantén tus importaciones de reportlab y utilidades igual)

# --- INTERFAZ STREAMLIT ACTUALIZADA ---
st.title("🛌 Ganesha: Generador de Remisiones")

with st.expander("👤 Información del Cliente", expanded=True):
    col1, col2 = st.columns(2)
    cli_nom = col1.text_input("Nombre Completo")
    cli_doc = col1.text_input("CC / NIT")
    vendedor = col1.text_input("Vendedor")
    cli_dir = col2.text_input("Dirección de Entrega")
    cli_tel = col2.text_input("Teléfono de Contacto")

st.subheader("📦 Detalles de los Productos")
st.info("Escribe directamente en la tabla. Puedes agregar filas al final.")

# Creamos una tabla editable vacía para empezar
df_items = pd.DataFrame(
    [
        {"Producto": "", "Cantidad": 1, "Precio": 0},
    ]
)

# El editor de datos permite escribir sin usar el caracter |
tabla_productos = st.data_editor(
    df_items,
    num_rows="dynamic", # Esto permite al usuario agregar más filas
    column_config={
        "Producto": st.column_config.TextColumn("Descripción del Producto", width="large"),
        "Cantidad": st.column_config.NumberColumn("Cant.", min_value=1, default=1),
        "Precio": st.column_config.NumberColumn("Precio Unitario ($)", min_value=0, format="$%d"),
    },
    hide_index=True,
)

with st.expander("📝 Otros Detalles"):
    num_rem = st.text_input("Número de Remisión", value=f"RM-{datetime.now().strftime('%Y%m')}-01")
    f_pago  = st.selectbox("Forma de Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])

if st.button("🛌 Generar PDF Profesional"):
    # Convertimos los datos de la tabla para el PDF
    items_validos = tabla_productos[tabla_productos["Producto"] != ""]
    
    if items_validos.empty or not cli_nom:
        st.warning("Por favor completa el nombre del cliente y al menos un producto.")
    else:
        # Procesamos los datos para tu función generar_pdf_remision
        items_lista = []
        subtotal = Decimal("0")
        for _, row in items_validos.iterrows():
            total_item = Decimal(str(row["Cantidad"])) * Decimal(str(row["Precio"]))
            subtotal += total_item
            items_lista.append({
                "desc": row["Producto"],
                "qty": row["Cantidad"],
                "price": row["Precio"],
                "amount": total_item
            })

        datos = {
            "empresa": {"nombre": "COLCHONES GANESHA", "nit": "7313764-2"},
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir, "tel": cli_tel},
            "items": items_lista, "total": subtotal, "numero": num_rem, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago, "vendedor": vendedor
        }
        
        path_pdf = generar_pdf_remision(datos)
        with open(path_pdf, "rb") as f:
            st.download_button("📥 Descargar Remisión PDF", f, file_name=f"{num_rem}.pdf")
        st.success("¡PDF generado con éxito!")
