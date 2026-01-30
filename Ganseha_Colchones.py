import streamlit as st
import os, tempfile, re
from datetime import datetime
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT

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

def generar_pdf_remision(datos, logo_path="logo.png"):
    # COLORES SOLICITADOS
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
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left, y, "DATOS DE LA EMPRESA")
    c.setFont("Helvetica", 8)
    y -= 4*mm
    c.drawString(left, y, "NIT: 7313764-2")
    c.drawString(left, y-4*mm, "Dirección: Calle 18 # 11 Este 84 Sur, Mosquera, Cundinamarca")
    c.drawString(left, y-8*mm, "Correo: jclivingstore23@gmail.com | Teléfono: 322-913-7616")
    
    # Caja de Remisión (Borde Azul Oscuro)
    c.setStrokeColor(AZUL_OSCURO)
    c.roundRect(right-90*mm, y-8*mm, 90*mm, 20*mm, 4, stroke=1)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(right-45*mm, y+5*mm, "REMISIÓN DE MERCANCÍA")
    c.setFont("Helvetica", 9)
    c.drawString(right-86*mm, y-2*mm, f"N°: {datos['numero']}")
    c.drawRightString(right-4*mm, y-2*mm, f"Fecha de emisión: {datos['fecha']}")
    
    # 3. Datos Cliente
    y -= 22*mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left, y, "DATOS DEL CLIENTE")
    c.setFont("Helvetica", 9)
    y -= 5*mm
    c.drawString(left, y, f"Nombre: {datos['cliente']['nombre']}")
    c.drawString(left, y-4*mm, f"Documento: {datos['cliente']['doc']}")
    c.drawString(left, y-8*mm, f"Dirección: {datos['cliente']['dir']}")
    c.drawString(left, y-12*mm, f"Teléfono: {datos['cliente']['tel']}")
    
    # 4. Tabla de Items (Cabecera Azul Claro)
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
    tw, th = table.wrapOn(c, left, y)
    table.drawOn(c, left, y-th)
    
    # 5. Forma de Pago y Total
    y = y - th - 8*mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y, f"Forma de pago: {datos['pago']}")
    
    # Caja Total (Fondo Azul Oscuro)
    c.setFillColor(AZUL_OSCURO)
    c.rect(right-55*mm, y-4*mm, 55*mm, 10*mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(right-52*mm, y-1*mm, "TOTAL")
    c.drawRightString(right-3*mm, y-1*mm, fmt_number(datos['total']))
    
    # 6. Bloque de Firmas
    y -= 22*mm
    c.setFillColor(AZUL_OSCURO)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y, "ENTREGA CONFORME")
    c.drawString(right-70*mm, y, "RECIBE CONFORME")
    
    y -= 15*mm
    c.setStrokeColor(AZUL_OSCURO)
    c.line(left, y, left+65*mm, y)
    c.line(right-65*mm, y, right, y)
    
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 7)
    c.drawString(left, y-4*mm, "Nombre y Firma del Transportador/Despachador")
    c.drawString(left, y-10*mm, "C.C.:")
    c.drawString(left+35*mm, y-10*mm, "Fecha y Hora de Entrega:")
    
    c.drawString(right-65*mm, y-4*mm, "Nombre y Firma del Cliente/Receptor")
    c.drawString(right-65*mm, y-10*mm, "C.C.:")
    c.drawString(right-30*mm, y-10*mm, "Fecha y Hora de Recibido:")
    
    # 7. Condiciones y Garantía (Texto exacto del PDF original)
    y -= 25*mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y, "CONDICIONES DE ENTREGA Y GARANTÍA")
    c.setFont("Helvetica", 7)
    y -= 4*mm
    lines = [
        "1. Recepción y Conformidad:",
        "- El cliente o receptor debe revisar la mercancía antes de firmar.",
        "- La firma en 'Recibe Conforme' certifica que los productos se entregaron completos y sin defectos físicos visibles.",
        "- No se aceptarán reclamos por daños físicos o estéticos luego de firmada la remisión.",
        "2. Uso de la Garantía:",
        "- La garantía cubre únicamente defectos de fabricación (5 años para el colchón, 1 año para la base) y no aplica por mal uso, derrames o limpieza inadecuada.",
        "- Para hacer efectiva la garantía, es indispensable presentar esta remisión."
    ]
    for line in lines:
        c.drawString(left, y, line)
        y -= 3.5*mm
        
    c.showPage()
    c.save()
    return file_path

# --- INTERFAZ STREAMLIT ---
st.title("🚀 Ganesha: Generador de Remisiones")

with st.expander("👤 Información del Cliente", expanded=True):
    col1, col2 = st.columns(2)
    cli_nom = col1.text_input("Nombre Completo")
    cli_doc = col1.text_input("Documento (C.C. / NIT)")
    cli_dir = col2.text_input("Dirección de Entrega")
    cli_tel = col2.text_input("Teléfono de Contacto")

with st.expander("📦 Detalles de Venta"):
    num_rem = st.text_input("Número de Remisión", value=f"RM-{datetime.now().strftime('%Y%m')}-01")
    f_pago  = st.selectbox("Forma de Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])
    items_raw = st.text_area("Productos (Nombre|Cantidad|Precio)", 
                             placeholder="Ej: Base Cama|1|250000",
                             help="Usa el símbolo | para separar. Un producto por línea.")

if st.button("🎨 Generar PDF Profesional"):
    if not cli_nom or not items_raw:
        st.warning("Por favor completa el nombre y los productos.")
    else:
        items, subtotal = parse_items(items_raw)
        datos = {
            "empresa": {"nombre": "COLCHONES GANESHA", "nit": "7313764-2"},
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir, "tel": cli_tel},
            "items": items, "total": subtotal, "numero": num_rem, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago
        }
        
        path_pdf = generar_pdf_remision(datos)
        
        with open(path_pdf, "rb") as f:
            st.download_button("📥 Descargar Remisión PDF", f, file_name=f"{num_rem}.pdf")
        st.success("¡PDF generado correctamente!")
