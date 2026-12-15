import streamlit as st
import pandas as pd
import os, tempfile, re
from datetime import datetime  # <--- LÍNEA CORREGIDA
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageOps
from streamlit_gsheets import GSheetsConnection
import requests


# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Ganesha - Remisiones Pro", layout="centered")
conn = st.connection("gsheets", type=GSheetsConnection)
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

# --- FOTOS DEL PRODUCTO ---
FOTO_MAX_W  = 56*mm   # ancho máximo de cada foto en el PDF
FOTO_MAX_H  = 45*mm   # alto máximo de cada foto en el PDF
FOTO_GAP    = 4*mm    # espacio entre fotos
FOTO_MAX_PX = 1200    # se reduce cada foto a este tamaño (PDF más liviano)
FOTOS_MAX   = 6       # máximo de fotos por remisión
MARGEN_INF  = 15*mm

def preparar_foto(archivo):
    """Abre una foto subida, corrige la rotación del celular, quita transparencias y la reduce."""
    archivo.seek(0)
    with Image.open(archivo) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            fondo = Image.new("RGB", im.size, (255, 255, 255))
            fondo.paste(im, mask=im.getchannel("A"))
            im = fondo
        else:
            im = im.convert("RGB")
        im.thumbnail((FOTO_MAX_PX, FOTO_MAX_PX))
        return im.copy()

def asegurar_espacio(c, y, alto_necesario):
    """Si lo que sigue no cabe en la hoja, pasa a una nueva y devuelve la nueva altura."""
    if y - alto_necesario < MARGEN_INF:
        c.showPage()
        return A4[1] - 15*mm
    return y

def dibujar_fotos(c, fotos, y, left, right, color_titulo, color_borde):
    """Dibuja las fotos en filas (hasta 3 por fila). Devuelve la nueva altura y."""
    medidas = []
    for im in fotos:
        iw, ih = im.size
        escala = min(FOTO_MAX_W/iw, FOTO_MAX_H/ih)
        medidas.append((ImageReader(im), iw*escala, ih*escala))

    # Agrupar en filas según el ancho disponible
    filas, fila, ancho = [], [], 0
    for m in medidas:
        extra = m[1] + (FOTO_GAP if fila else 0)
        if fila and ancho + extra > right - left:
            filas.append(fila); fila, ancho = [], 0; extra = m[1]
        fila.append(m); ancho += extra
    if fila:
        filas.append(fila)

    y = asegurar_espacio(c, y, 6*mm + max(m[2] for m in filas[0]))
    c.setFillColor(color_titulo); c.setFont("Helvetica-Bold", 10)
    c.drawString(left, y, "IMAGEN DEL PRODUCTO")
    c.setFillColor(colors.black)
    y -= 3*mm

    for fila in filas:
        alto = max(m[2] for m in fila)
        y = asegurar_espacio(c, y, alto + 2*mm)
        x = left
        for img, w, h in fila:
            y_img = y - alto + (alto - h)/2
            c.drawImage(img, x, y_img, width=w, height=h, mask="auto")
            c.setStrokeColor(color_borde); c.setLineWidth(0.6)
            c.rect(x, y_img, w, h, stroke=1, fill=0)
            x += w + FOTO_GAP
        y -= alto + FOTO_GAP
    return y

def generar_pdf_remision(datos, logo_path="logo.png"):
    AZUL_OSCURO = colors.HexColor("#08448F")
    AZUL_CLARO = colors.HexColor("#4673AB")
    
    tmpdir = tempfile.gettempdir()
    file_path = os.path.join(tmpdir, f"{datos['numero']}.pdf")
    c = canvas.Canvas(file_path, pagesize=A4)
    W, H = A4
    left, right = 15*mm, W-15*mm
    
    # 1. Banda Superior
    c.setFillColor(AZUL_OSCURO)
    c.rect(left, H-28*mm, right-left, 16*mm, stroke=0, fill=1)
    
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
    
    # Caja de Remisión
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
    
    # 4. Tabla de Items
    # --- BLOQUE DE TABLA CORREGIDO ---
    y -= 25*mm
    
    # Creamos un estilo para que el texto del producto se ajuste solo
    estilos = getSampleStyleSheet()
    estilo_producto = ParagraphStyle(
        'ProdStyle',
        parent=estilos['Normal'],
        fontSize=8,
        leading=9, # Espacio entre líneas
        alignment=0 # Alineado a la izquierda
    )

    # Encabezados de la tabla
    data = [[Paragraph("<b>Concepto</b>", estilo_producto), "Cant", "Precio", "Total"]]
    
    for it in datos["items"]:
        # Convertimos la descripción en un Paragraph para que detecte el ancho
        desc_p = Paragraph(it["desc"], estilo_producto)
        data.append([
            desc_p, 
            str(it["qty"]), 
            fmt_number(it["price"]), 
            fmt_number(it["amount"])
        ])
    
    # Definimos anchos fijos para que no se muevan (Total 180mm aprox)
    table = Table(data, colWidths=[95*mm, 20*mm, 32*mm, 33*mm])
    
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), AZUL_CLARO),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONT', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ALIGN', (1,1), (-1,-1), 'RIGHT'), # Cantidad, Precio y Total a la derecha
        ('ALIGN', (0,0), (0,-1), 'LEFT'),   # Concepto a la izquierda
        ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    
    tw, th = table.wrapOn(c, left, y)
    table.drawOn(c, left, y-th)
    y = y - th
    # --------------------------------

    # 4b. Fotos del producto (opcional)
    if datos.get("fotos"):
        y = dibujar_fotos(c, datos["fotos"], y - 6*mm, left, right, AZUL_OSCURO, AZUL_CLARO)

    # 5. Totales y Observaciones con Saltos de Línea
    y_pie = asegurar_espacio(c, y - 8*mm, 12*mm)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y_pie, f"Forma de pago: {datos['pago']}")
    
    # Caja Total
    c.setFillColor(AZUL_OSCURO)
    c.rect(right-55*mm, y_pie-4*mm, 55*mm, 10*mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 11)
    c.drawString(right-52*mm, y_pie-1*mm, "TOTAL")
    c.drawRightString(right-3*mm, y_pie-1*mm, fmt_number(datos['total']))
    
    # Observaciones
    y_pie -= 8*mm
    if datos['obs']:
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(left, y_pie, "OBSERVACIONES:")
        texto_obs = clean_text(datos['obs']).replace('\n', '<br/>')
        estilo_obs = ParagraphStyle('ObsStyle', fontName='Helvetica', fontSize=8, leading=10)
        p_obs = Paragraph(texto_obs, estilo_obs)
        w_p, h_p = p_obs.wrap(right-left-60*mm, 30*mm)
        p_obs.drawOn(c, left, y_pie - h_p - 1*mm)
        y_pie -= (h_p + 5*mm)
    
    # 6. Firmas y Garantía (Exacto a tu PDF)
    y_firmas = asegurar_espacio(c, y_pie - 15*mm, 25*mm)
    c.setFillColor(AZUL_OSCURO); c.setFont("Helvetica-Bold", 9)
    c.drawString(left, y_firmas, "ENTREGA CONFORME"); c.drawString(right-70*mm, y_firmas, "RECIBE CONFORME")
    y_linea = y_firmas - 15*mm
    c.setStrokeColor(AZUL_OSCURO); c.line(left, y_linea, left+65*mm, y_linea); c.line(right-65*mm, y_linea, right, y_linea)
    
    c.setFillColor(colors.black); c.setFont("Helvetica", 7)
    c.drawString(left, y_linea-4*mm, "Nombre y Firma del Transportador/Despachador")
    c.drawString(right-65*mm, y_linea-4*mm, "Nombre y Firma del Cliente/Receptor")
    
    y_garantia = asegurar_espacio(c, y_linea - 20*mm, 30*mm)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9); c.drawString(left, y_garantia, "CONDICIONES DE ENTREGA Y GARANTÍA")
    c.setFont("Helvetica", 7); y_garantia -= 4*mm
    condiciones = [
        "1. Recepción y Conformidad: El cliente debe revisar la mercancía antes de firmar.",
        "- El cliente o receptor debe revisar la mercancía antes de firmar.",
        "- La firma en 'Recibe Conforme' certifica que los productos se entregaron completos y sin defectos físicos visibles.",
        "- No se aceptarán reclamos por daños físicos o estéticos luego de firmada la remisión.",
        "2. Uso de la Garantía:",
        "- La garantía cubre únicamente defectos de fabricación (5 años para el colchón, 1 año para la base). y no aplica por mal uso, derrames o limpieza inadecuada.",
        "- Para hacer efectiva la garantía, es indispensable presentar esta remisión.",
    ]
    for linea in condiciones:
        c.drawString(left, y_garantia, linea)
        y_garantia -= 3.5*mm
        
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

st.subheader("📦 Productos")
df_init = pd.DataFrame([{"Producto": "", "Cant": 1, "Precio": 0}])
tabla_prod = st.data_editor(df_init, num_rows="dynamic", hide_index=True,
    column_config={
        "Producto": st.column_config.TextColumn("Producto", width="large"),
        "Cant": st.column_config.NumberColumn("Cant", min_value=1, default=1),
        "Precio": st.column_config.NumberColumn("Precio ($)", min_value=0),
    })

st.subheader("📷 Imagen del producto (opcional)")
fotos_subidas = st.file_uploader(
    f"Sube una o varias fotos del producto (máx. {FOTOS_MAX})",
    type=["png", "jpg", "jpeg", "webp"],
    accept_multiple_files=True,
    help="Desde el celular puedes tomar la foto directamente con la cámara.",
)
fotos_ok = []
if fotos_subidas:
    if len(fotos_subidas) > FOTOS_MAX:
        st.warning(f"Solo se incluirán las primeras {FOTOS_MAX} fotos.")
    for archivo in fotos_subidas[:FOTOS_MAX]:
        try:
            fotos_ok.append(preparar_foto(archivo))
        except Exception:
            st.warning(f"No se pudo leer '{archivo.name}'. ¿Es una imagen válida?")
    if fotos_ok:
        cols = st.columns(3)
        for i, im in enumerate(fotos_ok):
            cols[i % 3].image(im)

observaciones = st.text_area("Observaciones", help="Soporta saltos de línea (Enter)")

with st.expander("📝 Otros Detalles"):
    num_rem = st.text_input("N° Remisión", value=f"RM-{datetime.now().strftime('%Y%m')}-01")
    f_pago  = st.selectbox("Pago", ["Efectivo", "Transferencia", "Datafono", "Crédito"])

if st.button("🛌 Generar PDF"):
    items_validos = tabla_prod[tabla_prod["Producto"] != ""]
    if items_validos.empty or not cli_nom:
        st.warning("Completa el nombre y agrega productos.")
    else:
        items_lista = []
        total_f = Decimal("0")
        for _, r in items_validos.iterrows():
            sub = dec(r["Cant"]) * dec(r["Precio"])
            total_f += sub
            items_lista.append({"desc": clean_text(r["Producto"]), "qty": r["Cant"], "price": r["Precio"], "amount": sub})

        datos = {
            "cliente": {"nombre": cli_nom.upper(), "doc": cli_doc, "dir": cli_dir, "tel": cli_tel},
            "items": items_lista, "total": total_f, "numero": num_rem, 
            "fecha": datetime.now().strftime("%d-%m-%Y"),
            "pago": f_pago, "vendedor": vendedor, "obs": observaciones,
            "fotos": fotos_ok
        }
        # --- BLOQUE DE GUARDADO ---
        # 1. VALIDACIÓN DE DUPLICADOS
        try:
            # Traemos los números de remisión que ya existen en el Excel
            # (Usamos la conexión que ya teníamos configurada)
            df_historico = conn.read()
            numeros_existentes = df_historico["Numero_Remision"].astype(str).tolist()

            if datos["numero"] in numeros_existentes:
                st.error(f"🚫 El número de remisión {datos['numero']} ya existe. Por favor, verifica el consecutivo.")
                st.stop() # Esto detiene la ejecución: no guarda ni genera PDF
        except Exception as e:
            # Si el Excel está vacío o falla la lectura, dejamos pasar (es la primera venta)
            pass
       # --- BLOQUE DE GUARDADO POR WEBHOOK ---
        try:
            # PEGA AQUÍ LA URL QUE COPIASTE DE GOOGLE
            url_webhook = "https://script.google.com/macros/s/AKfycby7jqYZpD_8whJ3rtj56URGZ9I-Bn6aT32BJzfeOu9DIgs02nbKC8a9qsRWl3V9fUo/exec" 
            
            payload = {
                "Fecha": datos["fecha"],
                "Numero": datos["numero"],
                "Cliente": datos["cliente"]["nombre"],
                "Documento": datos["cliente"]["doc"],
                "Vendedor": datos["vendedor"],
                "Total": float(datos["total"]),
                "Pago": datos["pago"],
                "Obs": datos["obs"]
            }
            # Enviamos los datos al Excel
            response = requests.post(url_webhook, json=payload)
            
            if response.status_code == 200:
                st.success("✅ ¡Datos guardados en el histórico de Ganesha!")
            else:
                st.error("Error al conectar con el servidor de Google.")
        except Exception as e:
            st.error(f"Error de red: {e}")
            
        path_pdf = generar_pdf_remision(datos)
        with open(path_pdf, "rb") as f:
            st.download_button("📥 Descargar Remisión PDF", f, file_name=f"{num_rem}.pdf")
        st.success("¡PDF generado!")






