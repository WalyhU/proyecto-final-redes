# Protocolo educativo por capas — Redes de Computadoras II

Este proyecto implementa un protocolo propio de cuatro capas inspirado en el modelo OSI para el curso **Redes de Computadoras II**. Permite visualizar la encapsulación y desencapsulación de mensajes (texto, imágenes, binarios), simular condiciones de transmisión (pérdida, retraso) y demostrar retransmisiones con ACK en vivo desde una interfaz gráfica.

## Requerimientos

- Python 3.12
- Dependencias listadas en `requirements.txt` (solo bibliotecas estándar + Tkinter + Pillow)

Instalación:

```bash
python -m venv .venv
source .venv/bin/activate  # En PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Estructura del repositorio

```
README.md
requirements.txt
protocol/
    __init__.py
    layers.py
    encoder.py
    decoder.py
    checksum.py
    types.py
app/
    __init__.py
    gui.py
    node.py
    transport.py
    demo_scenarios.py
docs/
    arquitectura.md
    modelo_capas.md
    demostracion_paso_a_paso.md
    rubrica_cumplimiento.md
```

## Ejecutar la demostración

### 1. Usar la interfaz gráfica (recomendada)

1. Activar el entorno virtual e instalar dependencias.
2. En cada máquina (o en la misma máquina con puertos distintos), ejecutar:

   ```bash
   python -m app.gui
   ```

3. Configurar los parámetros:
   - Nombre del nodo (ej. `NodoA`, `NodoB`)
   - IP local y puerto local (por defecto `127.0.0.1:5001` para A, `127.0.0.1:5002` para B)
   - IP y puerto remotos apuntando al otro nodo
   - Direcciones MAC simuladas (solo para documentación)
   - Modo de transporte `udp` o `tcp`
   - Parámetros de pérdida (UDP) o retraso (TCP) según la condición que se quiera demostrar

4. Presionar **Iniciar nodo** en ambos lados.
5. Enviar textos o archivos. Cada transmisión mostrará:
   - Trazas de encapsulación (capas, encabezados, tamaño de payload)
   - Eventos de red (enviados, retransmisiones, ACK recibidos, pérdidas simuladas)
   - Contenido reconstruido en el receptor

### 2. Ejecutar nodos por línea de comandos (opcional)

El módulo `app.node` expone la clase `ProtocolNode` que se puede integrar en scripts para pruebas automatizadas o demostraciones sin GUI.

## Ejecutar en una sola máquina vs. dos máquinas

- **Misma máquina:** configurar `127.0.0.1` como IP local y remota en ambos nodos, usando puertos distintos (ej. `5001` y `5002`).
- **Dos máquinas en la misma red:** usar la dirección IP real de la máquina remota. Verificar que los puertos elegidos estén abiertos en los firewalls locales.
- **UDP vs TCP:** ambos modos usan la misma lógica de retransmisión de nuestra capa de transporte. UDP permite simular pérdida de paquetes porcentual; TCP añade retraso artificial para hablar de latencia.
- **Límite de tamaño en UDP:** los datagramas no deben superar ~60 KB. Para archivos grandes (imágenes, video) utilice el modo TCP o reduzca el tamaño del archivo.

## Demo rápida sugerida

1. Escenario base (UDP sin pérdida) para mostrar encapsulación limpia.
2. Activar pérdida UDP (30%) y enviar un texto: observar retransmisiones con la bandera `RETRANSMIT`.
3. Cambiar a TCP con retraso alto (0.5–1.5s) y enviar una imagen: explicar cómo la capa de transporte propia sigue generando ACK y cómo el retraso aparece en el log.

Pasos detallados, capturas y rubricas están en la carpeta `docs/`.

## Scripts y módulos principales

- `protocol/encoder.py` y `protocol/decoder.py`: lógica de encapsulación/desencapsulación produciendo trazas capa por capa.
- `protocol/layers.py`: definiciones de encabezados y validación de CRC.
- `app/transport.py`: canal físico real con sockets UDP/TCP + simulaciones de pérdida/retraso.
- `app/node.py`: lógica de retransmisión con stop-and-wait, gestión de ACK y eventos para la GUI.
- `app/gui.py`: interfaz visual para la presentación en clase.

## Licencia y créditos

El repositorio se genera como entrega académica para el Proyecto Final de **Redes de Computadoras II (2025)**. Se permite su reutilización con fines educativos citando la fuente original.
