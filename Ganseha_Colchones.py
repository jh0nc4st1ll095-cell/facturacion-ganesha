import streamlit as st
import pandas as pd
import os, tempfile, re
from datetime import datetime
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Ganesha - Remisiones Pro", layout="centered")

def dec(x): return Decimal(str(x))

def fmt_number(value):
    """Formato 1'210.000"""
    value = dec(value)
    s = f"{int(value):,}".replace(",", "'")
    parts = s.split("'")
    if len(parts) >= 2:
        s = "'".join(parts[:-1]) + "." + parts[-1]
    return s

def clean_text(s):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s)).strip()

def generar_pdf_remision(datos, logo_path="logo.png"):
    # COLORES EXACTOS DEL DISEÑO
    AZUL_OSCURO = colors.HexColor("#08448F")
    AZUL_CLARO = colors.HexColor("#4673AB")
    
    tmpdir = tempfile.gettempdir()
    file_path = os.path.join(tmpdir, f"{datos['numero']}.pdf")
    c = canvas.Canvas(file_path, pagesize=A4)
    W, H = A4
    left, right = 15*mm, W-15*mm
    
    # 1. Banda Superior (Azul Oscuro)
    c.setFillColor(AZUL_OSCURO)
    c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    
    if os.path.exists(logo_path):
        c.drawImage(logo_path, left+2*mm, H-26*mm, height=12*mm, preserveAspectRatio=True, mask='auto')
    
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(left+45*mm, H-20*mm, "COLCHONES GANESHA")
    
    # 2. Datos Empresa
    c.setFillColor(colors.black)
    y = H - 38*mm
    c.setFont("Helvetica-Bold", 10); c.drawString(left, y, "DATOS DE LA EMPRESA")
    c.setFont("Helvetica", 8); y -= 4*mm
    c.drawString(left, y, "NIT: 7313764-2")
    c.drawString(left, y-4*mm, "Dirección: Calle 18 # 11 Este 84 Sur, Mosquera, Cundinamarca")
    c.drawString(left, y-8*mm, "Correo: jclivingstore23@gmail.com | Teléfono: 322-913-7616")
    
    # Caja de Remisión (Derecha)
    c.setStrokeColor(AZUL_OSCURO)
    c.roundRect(right-90*mm, y-8*mm, 90*mm, 20*mm, 4, stroke=1)
    c.setFont("Helvetica-Bold", 11); c.drawCentredString(right-45*mm, y+5*mm, "REMISIÓN DE MERCANCÍA")
    c.setFont("Helvetica", 9)
    c.drawString(right-86*mm, y-2*mm, f"N°: {datos['numero']}")
    c.drawRightString(right-4*mm, y-2*mm, f"Fecha de emisión: {datos['fecha']}")
    
    # 3. Datos Cliente
    y -= 22*mm
    c.setFont("Helvetica-Bold", 10); c.drawString(left, y, "DATOS DEL CLIENTE")
    c.setFont("Helvetica", 9); y -= 5*mm
    c.drawString(left, y, f"Nombre: {datos['cliente']['nombre']}")
    c.drawString(left, y-4*mm, f"Documento: {datos['cliente']['doc']}")
    c.drawString(left, y-8*mm, f"Dirección: {datos['cliente']['dir']}")
    c.drawString(left, y-12*mm, f"Teléfono: {datos['cliente']['tel']}")
    c.drawRightString(right, y-12*mm, f"Vendedor: {datos['vendedor']}")
    
    # 4. Tabla de Items (Diseño de columnas solicitado)
    y -= 25*mm
    data = [["Concepto", "Cantidad", "Precio", "Total"]]
    for it in datos["items"]:
        data.append([it["desc"], str(it["qty"]), fmt_number(it["price"]), fmt_number(it["amount"])])
    
    table = Table(data, colWidths=[90*mm, 20*mm, 35*mm, 35*mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), AZUL_CLARO),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONT', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ALIGN', (1,1), (-1,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    tw, th = table.wrapOn(c, left, y); table.drawOn(c, left, y-th)
    
    # 5. Observaciones y Totales
    y = y - th - 8*mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y, f"Forma de pago: {datos['pago']}")
    
    # Caja de Observaciones
    if datos['obs']:
        y -= 6*mm
        c.setFont("Helvetica-Bold", 8); c.drawString(left, y, "OBSERVACIONES:")
        c.setFont("Helvetica", 8); y -= 4*mm
        c.drawString(left, y, datos['obs'][:120]) # Límite de caracteres para no romper el diseño
    
    # Caja Total
    c.setFillColor(AZUL_OSCURO)
    c.rect(right-55*mm, y-4*mm, 55*mm, 10*mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 11)
    c.drawString(right-52*mm, y-1*mm, "TOTAL")
    c.drawRightString(right-3*mm, y-1*mm, fmt_number(datos['total']))
    
    # 6. Bloque de Firmas
    y -= 22*mm
    c.setFillColor(AZUL_OSCURO); c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y, "ENTREGA CONFORME"); c.drawString(right-70*mm, y, "RECIBE CONFORME")
    y -= 15*mm
    c.setStrokeColor(AZUL_OSCURO); c.line(left, y, left+65*mm, y); c.line(right-65*mm, y, right, y)
    
    c.setFillColor(colors.black); c.setFont("Helvetica", 7)
    c.drawString(left, y-4*mm, "Nombre y Firma del Transportador/Despachador")
    c.drawString(right-65*mm, y-4*mm, "Nombre y Firma del Cliente/Receptor")
    
    # 7. Garantía
    y -= 25*mm
    c.setFont("Helvetica-Bold", 9); c.drawString(left, y, "CONDICIONES DE ENTREGA Y GARANTÍA")
    c.setFont("Helvetica", 7); y -= 4*mm
    c.drawString(left, y, "1. Revisar mercancía antes de firmar. 2. Garantía: 5 años colchón, 1 año base (fabricación).")
    c.drawString(left, y-3.5*mm, "3. Indispensable presentar esta remisión para cualquier trámite.")
        
    c.showPage(); c.save()
    return file_path

# --- INTERFAZ STREAMLIT ---
st.title("🛌 Ganesha: Generador de Remisiones")

with st.expander("👤 Información del Cliente", expanded=True):
    col1, col2 = st.columns(2)
    cli_nom = col1.text_input("Nombre Completo")
    cli_doc = col1.text_input("CC / NIT")
    vendedor = col1.text_input("Vendedor")
    cli_dir = col2.text_input("Dirección de Entrega")
    cli_tel = col2.text_input("Teléfono de Contacto")

st.subheader("📦 Detalles de los Productos")
st.info("Escribe directamente en la tabla. Agrega filas con el botón '+' al final de la misma.")

# Tabla editable para evitar el uso del carácter |
df_items = pd.DataFrame([{"Producto": "", "Cant": 1, "Precio": 0}])
tabla_prod = st.data_editor(
    df_items,
    num_rows="dynamic",
    column_config={
        "Producto": st.column_config.TextColumn("Descripción", width="large"),
        "Cant": st.column_config.NumberColumn("Cant", min_value=1, default=1),
        "Precio": st.column_config.NumberColumn("Precio ($)", min_value=0),
    },
    hide_index=True,
)

obs = st.text_area("Observaciones adicionales", placeholder="Ej: Entregar después de las 2:00 PM...")

with st.expander("📝 Otros Detalles"):
    num_rem = st.text_input("Número de Remisión", value=f"RM-{datetime.now().strftime('%Y%m')}-01")
    f_pago  = st.selectbox("Forma de Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])

if st.button("🛌 Generar PDF Profesional"):
    items_validos = tabla_prod[tabla_prod["Producto"] != ""]
    
    if items_validos.empty or not cli_nom:
        st.warning("Por favor completa el nombre del cliente y agrega productos.")
    else:
        items_lista = []
        total_final = Decimal("0")
        for _, row in items_validos.iterrows():
            sub = dec(row["Cant"]) * dec(row["Precio"])
            total_final += sub
            items_lista.append({
                "desc": clean_text(row["Producto"]),
                "qty": row["Cant"],
                "price": row["Precio"],
                "amount": sub
            })

        datos_final = {
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir, "tel": cli_tel},
            "items": items_lista, "total": total_final, "numero": num_rem, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago, "vendedor": vendedor, "obs": obs
        }
        
        path_pdf = generar_pdf_remision(datos_final)
        with open(path_pdf, "rb") as f:
            st.download_button("📥 Descargar Remisión PDF", f, file_name=f"{num_rem}.pdf")
        st.success("¡PDF generado con el diseño correcto!")
