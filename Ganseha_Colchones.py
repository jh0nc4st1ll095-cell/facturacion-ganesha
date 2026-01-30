import streamlit as st
import os, tempfile, re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

# Librerías de ReportLab
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Ganesha - Remisiones", layout="centered")

def dec(x): return Decimal(str(x))

def fmt_number(value, decimals=0):
    value = dec(value)
    s = f"{int(value):,}".replace(",", "'")
    parts = s.split("'")
    if len(parts) >= 2:
        s = "'".join(parts[:-1]) + "." + parts[-1]
    return s

def clean_text(s):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s)).strip()

def parse_items(text):
    items, subtotal = [], Decimal("0")
    for line in (text or "").strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3:
            desc, qty, price = parts[0], dec(parts[1]), dec(parts[2])
            amount = qty * price
            subtotal += amount
            items.append({"desc": clean_text(desc), "qty": qty, "price": price, "amount": amount})
    return items, subtotal

# --- FUNCIÓN GENERADORA DEL DISEÑO ORIGINAL ---
def generar_pdf_remision(datos, logo_path=None):
    primary_rgb = (243/255, 90/255, 31/255) # El naranja de Ganesha
    primary_dark = (180/255, 60/255, 20/255)
    
    tmpdir = tempfile.gettempdir()
    file_path = os.path.join(tmpdir, f"{datos['numero']}.pdf")
    c = canvas.Canvas(file_path, pagesize=A4)
    W, H = A4
    left, right = 15*mm, W-15*mm
    
    # Banda superior naranja
    c.setFillColor(colors.Color(*primary_rgb))
    c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    
    if logo_path and os.path.exists(logo_path):
        c.drawImage(logo_path, left+2*mm, H-26*mm, height=12*mm, preserveAspectRatio=True, mask='auto')
    
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(left+45*mm, H-20*mm, datos["empresa"]["nombre"].upper())
    
    # Datos Empresa
    c.setFillColor(colors.black)
    y = H - 38*mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left, y, "DATOS DE LA EMPRESA")
    c.setFont("Helvetica", 9)
    y -= 5*mm
    c.drawString(left, y, f"NIT: {datos['empresa']['nit']}")
    c.drawString(left, y-4*mm, f"Dirección: {datos['empresa']['direccion']}")
    
    # Caja Remisión
    c.setStrokeColor(colors.Color(*primary_rgb))
    c.roundRect(right-85*mm, y-8*mm, 85*mm, 18*mm, 3, stroke=1)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(right-42*mm, y+2*mm, "REMISIÓN DE MERCANCÍA")
    c.setFont("Helvetica", 9)
    c.drawString(right-82*mm, y-5*mm, f"N°: {datos['numero']}")
    c.drawRightString(right-3*mm, y-5*mm, f"Fecha: {datos['fecha']}")
    
    # Datos Cliente
    y -= 18*mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left, y, "DATOS DEL CLIENTE")
    c.setFont("Helvetica", 9)
    y -= 5*mm
    c.drawString(left, y, f"Nombre: {datos['cliente']['nombre']}")
    c.drawString(left, y-4*mm, f"Documento: {datos['cliente']['doc']}")
    c.drawString(left, y-8*mm, f"Dirección: {datos['cliente']['dir']}")
    
    # Tabla de Items
    y -= 20*mm
    data = [["Concepto", "Cant", "Precio", "Total"]]
    for it in datos["items"]:
        data.append([it["desc"], str(it["qty"]), fmt_number(it["price"]), fmt_number(it["amount"])])
    
    table = Table(data, colWidths=[95*mm, 20*mm, 32*mm, 32*mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.Color(0.95, 0.95, 0.95)),
        ('LINEBELOW', (0,0), (-1,0), 1, colors.Color(*primary_rgb)),
        ('FONT', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ALIGN', (1,1), (-1,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.1, colors.lightgrey)
    ]))
    tw, th = table.wrapOn(c, left, y)
    table.drawOn(c, left, y-th)
    
    # Bloque de firmas y condiciones (como tu original)
    y_firmas = y - th - 15*mm
    c.line(left, y_firmas, left+60*mm, y_firmas)
    c.line(right-60*mm, y_firmas, right, y_firmas)
    c.setFont("Helvetica", 8)
    c.drawString(left, y_firmas-4*mm, "ENTREGA CONFORME")
    c.drawString(right-60*mm, y_firmas-4*mm, "RECIBE CONFORME")

    # Total destacado
    c.setFillColor(colors.Color(*primary_rgb))
    c.rect(right-50*mm, y_firmas-15*mm, 50*mm, 10*mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(right-3*mm, y_firmas-12*mm, f"TOTAL: {fmt_number(datos['total'])}")
    
    c.showPage()
    c.save()
    return file_path

# --- INTERFAZ ---
st.title("Generador Ganesha")
col1, col2 = st.columns(2)
with col1:
    cli_nom = st.text_input("Cliente")
    cli_doc = st.text_input("Documento")
with col2:
    cli_dir = st.text_input("Dirección")
    num_rem = st.text_input("N° Remisión", value=f"RM-{datetime.now().strftime('%Y%m%d')}-01")

items_raw = st.text_area("Items (Producto|Cant|Precio)", "Base Cama|1|250000")

if st.button("Generar PDF Profesional"):
    items, subtotal = parse_items(items_raw)
    datos = {
        "empresa": {"nombre": "COLCHONES GANESHA", "nit": "7313764-2", "direccion": "Mosquera, Cundinamarca"},
        "cliente": {"nombre": cli_nom, "doc": cli_doc, "dir": cli_dir},
        "items": items, "total": subtotal, "numero": num_rem, 
        "fecha": datetime.now().strftime("%d-%m-%Y")
    }
    # Buscamos el logo que ya subiste a GitHub
    path_pdf = generar_pdf_remision(datos, logo_path="logo.png")
    with open(path_pdf, "rb") as f:
        st.download_button("Descargar PDF", f, file_name=f"{num_rem}.pdf")
