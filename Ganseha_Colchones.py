import streamlit as st
import pandas as pd
from streamlit_gsheets import GSheetsConnection
import os, tempfile, re
from datetime import datetime
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Ganesha - Remisiones Pro", layout="centered")

def dec(x): return Decimal(str(x))

def fmt_number(value):
    value = dec(value)
    s = f"{int(value):,}".replace(",", "'")
    parts = s.split("'")
    if len(parts) >= 2:
        s = "'".join(parts[:-1]) + "." + parts[-1]
    return s

def clean_text(s):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s)).strip()

# --- FUNCIÓN PDF (Mantiene tu diseño profesional) ---
def generar_pdf_remision(datos, logo_path="logo.png"):
    AZUL_OSCURO = colors.HexColor("#08448F")
    AZUL_CLARO = colors.HexColor("#4673AB")
    tmpdir = tempfile.gettempdir()
    file_path = os.path.join(tmpdir, f"{datos['numero']}.pdf")
    c = canvas.Canvas(file_path, pagesize=A4)
    W, H = A4
    left, right = 15*mm, W-15*mm
    
    # Banda Superior
    c.setFillColor(AZUL_OSCURO); c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 14)
    c.drawString(left+45*mm, H-20*mm, "COLCHONES GANESHA")
    
    # Datos Empresa y Caja Remisión
    c.setFillColor(colors.black); y = H - 38*mm
    c.setFont("Helvetica", 8); c.drawString(left, y, "NIT: 7313764-2")
    c.setStrokeColor(AZUL_OSCURO); c.roundRect(right-90*mm, y-8*mm, 90*mm, 20*mm, 4, stroke=1)
    c.setFont("Helvetica-Bold", 11); c.drawCentredString(right-45*mm, y+5*mm, "REMISIÓN DE MERCANCÍA")
    c.setFont("Helvetica", 9); c.drawString(right-86*mm, y-2*mm, f"N°: {datos['numero']}")
    c.drawRightString(right-4*mm, y-2*mm, f"Fecha: {datos['fecha']}")
    
    # Datos Cliente
    y -= 25*mm; c.setFont("Helvetica-Bold", 10); c.drawString(left, y, "DATOS DEL CLIENTE")
    c.setFont("Helvetica", 9); y -= 5*mm
    c.drawString(left, y, f"Nombre: {datos['cliente']['nombre']}")
    c.drawString(left, y-4*mm, f"Documento: {datos['cliente']['doc']}")
    c.drawString(left, y-8*mm, f"Dirección: {datos['cliente']['dir']}")
    c.drawRightString(right, y-12*mm, f"Vendedor: {datos['vendedor']}")
    
    # Tabla Items
    y -= 25*mm
    data = [["Concepto", "Cantidad", "Precio", "Total"]]
    for it in datos["items"]:
        data.append([it["desc"], str(it["qty"]), fmt_number(it["price"]), fmt_number(it["amount"])])
    table = Table(data, colWidths=[90*mm, 20*mm, 35*mm, 35*mm])
    table.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), AZUL_CLARO), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey)]))
    tw, th = table.wrapOn(c, left, y); table.drawOn(c, left, y-th)
    
    # Totales y Observaciones
    y_pie = y - th - 10*mm
    c.setFillColor(AZUL_OSCURO); c.rect(right-55*mm, y_pie-4*mm, 55*mm, 10*mm, fill=1)
    c.setFillColor(colors.white); c.drawRightString(right-3*mm, y_pie-1*mm, fmt_number(datos['total']))
    
    if datos['obs']:
        c.setFillColor(colors.black); c.setFont("Helvetica", 8)
        texto_obs = clean_text(datos['obs']).replace('\n', '<br/>')
        p_obs = Paragraph(f"<b>OBSERVACIONES:</b> {texto_obs}", ParagraphStyle('Obs', fontSize=8))
        w_p, h_p = p_obs.wrap(right-left-60*mm, 30*mm); p_obs.drawOn(c, left, y_pie - h_p)

    c.showPage(); c.save()
    return file_path

# --- INTERFAZ ---
st.title("🛌 Ganesha: Remisiones")

conn = st.connection("gsheets", type=GSheetsConnection)

with st.container():
    st.subheader("👤 Datos del Cliente")
    cli_nom = st.text_input("Nombre Completo")
    col_c1, col_c2 = st.columns(2)
    cli_doc = col_c1.text_input("CC / NIT")
    vendedor = col_c2.text_input("Vendedor")
    cli_dir = st.text_input("Dirección de Entrega")
    cli_tel = st.text_input("Teléfono")

st.subheader("📦 Productos")
df_init = pd.DataFrame([{"Producto": "", "Cant": 1, "Precio": 0}])
tabla_prod = st.data_editor(df_init, num_rows="dynamic", hide_index=True, use_container_width=True)

st.subheader("📝 Detalles de Remisión")
num_rem = st.text_input("N° Remisión", value=f"RM-{datetime.now().strftime('%Y%m')}-01")
f_pago  = st.selectbox("Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])
observaciones = st.text_area("Observaciones")

if st.button("🛌 Generar y Guardar Histórico", use_container_width=True):
    items_validos = tabla_prod[tabla_prod["Producto"] != ""]
    if items_validos.empty or not cli_nom:
        st.warning("Completa el nombre y productos.")
    else:
        items_lista = []
        total_f = Decimal("0")
        for _, r in items_validos.iterrows():
            sub = dec(r["Cant"]) * dec(r["Precio"])
            total_f += sub
            items_lista.append({"desc": r["Producto"], "qty": r["Cant"], "price": r["Precio"], "amount": sub})

        datos = {
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir, "tel": cli_tel},
            "items": items_lista, "total": total_f, "numero": num_rem, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago, "vendedor": vendedor, "obs": observaciones
        }
        
        # 1. Guardar en Google Sheets (Histórico)
        try:
            nuevo_registro = pd.DataFrame([{
                "Fecha": datos["fecha"],
                "Numero_Remision": datos["numero"],
                "Cliente": datos["cliente"]["nombre"],
                "Documento": datos["cliente"]["doc"],
                "Vendedor": datos["vendedor"],
                "Total": float(datos["total"]),
                "Metodo_Pago": datos["pago"],
                "Observaciones": datos["obs"]
            }])
            # Usamos el link que me pasaste
            url_sheet = "https://docs.google.com/spreadsheets/d/1Nv69VetcvJJOmztACYI14EleyNq6eL2IDjSluLtzOkQ/edit?usp=sharing"
            existente = conn.read(spreadsheet=url_sheet)
            actualizado = pd.concat([existente, nuevo_registro], ignore_index=True)
            conn.update(spreadsheet=url_sheet, data=actualizado)
            st.success("✅ ¡Datos guardados en el histórico!")
        except Exception as e:
            st.error(f"No se pudo guardar en el Excel: {e}")
        
        # 2. Generar PDF
        pdf = generar_pdf_remision(datos)
        with open(pdf, "rb") as f:
            st.download_button("📥 Descargar PDF", f, file_name=f"{num_rem}.pdf", use_container_width=True)
