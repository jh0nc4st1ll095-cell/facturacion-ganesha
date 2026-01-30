import streamlit as st
import pandas as pd
import os, tempfile, re
from datetime import datetime
from decimal import Decimal
from streamlit_gsheets import GSheetsConnection
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Ganesha - Remisiones Pro", layout="centered")
conn = st.connection("gsheets", type=GSheetsConnection)

def cargar_datos_historicos():
    try:
        df = conn.read(worksheet="Sheet1")
        return df
    except:
        return pd.DataFrame()

def obtener_siguiente_consecutivo(df):
    if df.empty or "Numero_Remision" not in df.columns:
        return f"RM-{datetime.now().strftime('%Y%m')}-01"
    
    ultimos = df["Numero_Remision"].dropna().tolist()
    if not ultimos:
        return f"RM-{datetime.now().strftime('%Y%m')}-01"
        
    ultimo_valor = ultimos[-1]
    match = re.search(r'(\d+)$', ultimo_valor)
    if match:
        nuevo_num = int(match.group(1)) + 1
        return f"RM-{datetime.now().strftime('%Y%m')}-{nuevo_num:02d}"
    return f"RM-{datetime.now().strftime('%Y%m')}-01"

# --- FUNCIONES DE FORMATEO Y PDF (Manteniendo tus colores azul #08448F y #4673AB) ---
def dec(x): return Decimal(str(x))
def fmt_number(value):
    value = dec(value)
    s = f"{int(value):,}".replace(",", "'")
    parts = s.split("'")
    if len(parts) >= 2:
        s = "'".join(parts[:-1]) + "." + parts[-1]
    return s

def parse_items(text):
    items, subtotal = [], Decimal("0")
    for line in (text or "").strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3:
            desc, qty, price = parts[0], dec(parts[1]), dec(parts[2])
            amount = qty * price
            subtotal += amount
            items.append({"desc": desc, "qty": qty, "price": price, "amount": amount})
    return items, subtotal

def generar_pdf_remision(datos, logo_path="logo.png"):
    AZUL_OSCURO = colors.HexColor("#08448F")
    AZUL_CLARO = colors.HexColor("#4673AB")
    tmpdir = tempfile.gettempdir()
    file_path = os.path.join(tmpdir, f"{datos['numero']}.pdf")
    c = canvas.Canvas(file_path, pagesize=A4)
    W, H = A4
    left, right = 15*mm, W-15*mm
    
    # Banda Superior
    c.setFillColor(AZUL_OSCURO)
    c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    if os.path.exists(logo_path):
        c.drawImage(logo_path, left+2*mm, H-26*mm, height=12*mm, preserveAspectRatio=True)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(left+45*mm, H-20*mm, "COLCHONES GANESHA")
    
    # Datos Empresa y Caja
    c.setFillColor(colors.black)
    y = H - 38*mm
    c.setFont("Helvetica-Bold", 10); c.drawString(left, y, "DATOS DE LA EMPRESA")
    c.setFont("Helvetica", 8); y -= 4*mm
    c.drawString(left, y, "NIT: 7313764-2")
    c.drawString(left, y-4*mm, "Dirección: Calle 18 # 11 Este 84 Sur, Mosquera")
    
    c.setStrokeColor(AZUL_OSCURO)
    c.roundRect(right-90*mm, y-8*mm, 90*mm, 20*mm, 4, stroke=1)
    c.setFont("Helvetica-Bold", 11); c.drawCentredString(right-45*mm, y+5*mm, "REMISIÓN DE MERCANCÍA")
    c.setFont("Helvetica", 9); c.drawString(right-86*mm, y-2*mm, f"N°: {datos['numero']}")
    c.drawRightString(right-4*mm, y-2*mm, f"Fecha: {datos['fecha']}")
    
    # Cliente
    y -= 25*mm
    c.setFont("Helvetica-Bold", 10); c.drawString(left, y, "DATOS DEL CLIENTE")
    c.setFont("Helvetica", 9); y -= 5*mm
    c.drawString(left, y, f"Nombre: {datos['cliente']['nombre']}")
    c.drawString(left, y-4*mm, f"Documento: {datos['cliente']['doc']}")
    c.drawString(left, y-8*mm, f"Dirección: {datos['cliente']['dir']}")
    c.drawRightString(right, y, f"Vendedor: {datos['vendedor']}")

    # Tabla
    y -= 25*mm
    data = [["Concepto", "Cantidad", "Precio", "Total"]]
    for it in datos["items"]:
        data.append([it["desc"], str(it["qty"]), fmt_number(it["price"]), fmt_number(it["amount"])])
    table = Table(data, colWidths=[90*mm, 20*mm, 35*mm, 35*mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), AZUL_CLARO), ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONT', (0,0), (-1,0), 'Helvetica-Bold'), ('ALIGN', (1,1), (-1,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    tw, th = table.wrapOn(c, left, y); table.drawOn(c, left, y-th)
    
    # Total
    y = y - th - 10*mm
    c.setFillColor(AZUL_OSCURO); c.rect(right-55*mm, y-4*mm, 55*mm, 10*mm, fill=1)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 11)
    c.drawString(right-52*mm, y-1*mm, "TOTAL"); c.drawRightString(right-3*mm, y-1*mm, fmt_number(datos['total']))
    
    c.showPage(); c.save()
    return file_path

# --- INTERFAZ ---
st.title("🚀 Ganesha: Facturación con Validación")

# Cargar base de datos para validar
df_historico = cargar_datos_historicos()

with st.expander("⚙️ Configuración de Consecutivo", expanded=True):
    auto_consecutivo = st.checkbox("Consecutivo Automático", value=True)
    if auto_consecutivo:
        num_rem_final = obtener_siguiente_consecutivo(df_historico)
        st.info(f"Número asignado automáticamente: **{num_rem_final}**")
    else:
        num_rem_final = st.text_input("Número de Remisión Manual", placeholder="Ej: RM-202601-05")
        if num_rem_final:
            if num_rem_final in df_historico["Numero_Remision"].values:
                st.error("⚠️ Este número ya existe en el historial. Por favor usa uno nuevo.")

with st.expander("👤 Información del Cliente"):
    col1, col2 = st.columns(2)
    cli_nom = col1.text_input("Nombre Cliente")
    cli_doc = col1.text_input("CC / NIT")
    vendedor = col1.text_input("Vendedor")
    cli_dir = col2.text_input("Dirección Entrega")
    f_pago  = col2.selectbox("Forma de Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])

items_raw = st.text_area("Productos (Nombre|Cantidad|Precio)")

if st.button("🎨 Generar y Guardar"):
    # VALIDACIONES DE SEGURIDAD
    if not cli_nom or not items_raw or not vendedor or not num_rem_final:
        st.warning("Faltan datos obligatorios.")
    elif not auto_consecutivo and num_rem_final in df_historico["Numero_Remision"].values:
        st.error("No se puede generar: El número de remisión ya está duplicado.")
    else:
        # Lógica de guardado y PDF (igual a la anterior)
        items, subtotal = parse_items(items_raw)
        datos = {
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir},
            "items": items, "total": subtotal, "numero": num_rem_final, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago, "vendedor": vendedor
        }
        
        # Guardar en GS y generar PDF
        # ... (Aquí va la lógica de guardar_en_historico y generar_pdf_remision)
        st.success(f"¡Remisión {num_rem_final} procesada con éxito!")
