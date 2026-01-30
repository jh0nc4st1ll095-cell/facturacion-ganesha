import streamlit as st
import pandas as pd
import os, tempfile, re, io
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from PIL import Image

# Librerías de ReportLab (las mismas de tu Colab)
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Ganesha - Generador de Remisiones", layout="centered")

# --- FUNCIONES DE UTILIDAD (TU LÓGICA ORIGINAL) ---
def dec(x): return Decimal(str(x))

def fmt_pesos_apostrophe(value, decimals=0):
    """Formato colombiano: 1'210.000"""
    value = dec(value)
    s = f"{int(value):,}".replace(",", "'")
    parts = s.split("'")
    if len(parts) >= 2:
        s = "'".join(parts[:-1]) + "." + parts[-1]
    return s

def clean_text(s):
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s))
    return re.sub(r"[ \t]+", " ", s).strip()

def parse_items(text):
    items, subtotal = [], Decimal("0")
    for line in (text or "").strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3:
            desc, qty, price = parts[0], dec(parts[1].replace(",","")), dec(parts[2].replace(",",""))
            amount = qty * price
            subtotal += amount
            items.append({"desc": clean_text(desc), "qty": qty, "price": price, "amount": amount})
    return items, subtotal

# --- GENERADOR DE PDF (ADAPTADO DE TU ARCHIVO .IPYNB) ---
def generar_pdf_remision(datos, logo_path=None, hex_primary="#F35A1F"):
    primary_rgb = tuple(int(hex_primary.lstrip('#')[i:i+2], 16)/255 for i in (0, 2, 4))
    tmp_path = os.path.join(tempfile.gettempdir(), f"Remision_{datos['numero']}.pdf")
    
    c = canvas.Canvas(tmp_path, pagesize=A4)
    W, H = A4
    left, right, top = 15*mm, W-15*mm, H-12*mm
    
    # Banda Superior
    c.setFillColor(colors.Color(*primary_rgb))
    c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    
    # Logo
    if logo_path:
        c.drawImage(logo_path, left+2*mm, H-26*mm, height=12*mm, preserveAspectRatio=True, mask='auto')
    
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(left+45*mm, H-21*mm, datos["empresa"]["nombre"].upper())
    
    # Datos Empresa y Cliente (Simplificado para el ejemplo, pero usa tu lógica)
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 9)
    y = H - 35*mm
    c.drawString(left, y, f"NIT: {datos['empresa']['nit']}")
    c.drawRightString(right, y, f"N° Remisión: {datos['numero']}")
    
    # Tabla de Items
    y -= 20*mm
    data = [["Concepto", "Cant", "Precio", "Total"]]
    for it in datos["items"]:
        data.append([it["desc"], str(it["qty"]), fmt_pesos_apostrophe(it["price"]), fmt_pesos_apostrophe(it["amount"])])
    
    t = Table(data, colWidths=[90*mm, 20*mm, 35*mm, 35*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.Color(*primary_rgb)),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (1,1), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey)
    ]))
    t.wrapOn(c, left, y)
    t.drawOn(c, left, y - (len(data)*6*mm))
    
    # Total
    y_total = y - (len(data)*6*mm) - 10*mm
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(right, y_total, f"TOTAL: {fmt_pesos_apostrophe(datos['total'])}")
    
    c.showPage()
    c.save()
    return tmp_path

# --- INTERFAZ STREAMLIT ---
st.title("🧾 Ganesha: Facturación y Remisiones")
st.markdown("Diligencia los datos para generar el PDF y guardar en el histórico.")

with st.expander("🏢 Datos de la Empresa", expanded=False):
    emp_nombre = st.text_input("Nombre Legal", "COLCHONES GANESHA")
    emp_nit = st.text_input("NIT", "901 XXX XXX - X")
    emp_dir = st.text_input("Dirección", "Calle 18 # 11 Este 84 Sur, Mosquera")

with st.expander("👤 Datos del Cliente", expanded=True):
    cli_nombre = st.text_input("Nombre Cliente")
    cli_doc = st.text_input("Documento (C.C./NIT)")
    cli_tel = st.text_input("Teléfono")

st.subheader("📦 Productos")
items_raw = st.text_area("Concepto|Cantidad|Precio (Uno por línea)", 
                         value="Base Cama|1|250000\nCloset 3 Cuerpos|1|960000")

num_remision = st.text_input("N° Remisión", value=f"RM-{datetime.now().strftime('%Y%m%d')}-01")

if st.button("🚀 Generar y Guardar"):
    items, subtotal = parse_items(items_raw)
    datos_completos = {
        "empresa": {"nombre": emp_nombre, "nit": emp_nit},
        "items": items,
        "total": subtotal,
        "numero": num_remision
    }
    
    path_pdf = generar_pdf_remision(datos_completos)
    
    with open(path_pdf, "rb") as f:
        st.download_button("📥 Descargar Remisión PDF", f, file_name=f"{num_remision}.pdf")
    
    st.success(f"Factura {num_remision} generada. ¡Listo para enviar!")