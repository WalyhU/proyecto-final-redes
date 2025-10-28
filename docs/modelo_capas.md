# Modelo por capas propuesto

## Objetivo académico

El curso **Redes de Computadoras II** solicita *visualizar el proceso de transmisión, las condiciones de transmisión, los encabezados y cómo se ensamblan/desensamblan los datos*. El modelo didáctico de este proyecto cumple el objetivo al proveer:

- Encabezados definidos capa por capa con campos explícitos.
- Trazas automáticas que muestran el tamaño del payload tras cada encapsulación y desencapsulación.
- Simulación de condiciones de transmisión (pérdida y retraso) que activan la lógica de retransmisión y permiten discutir tipos de transmisión (confiable vs. no confiable).

## Comparación con el Modelo OSI tradicional

| Modelo OSI           | Capa propuesta | Rol principal                                                           | Campos agregados                                                                                 |
|----------------------|----------------|-------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| Aplicación / Presentación | **Capa de Aplicación (AppLayer)** | Describe el tipo de contenido que viaja y su tamaño real.               | `content_type`, `filename`, `size_bytes`                                                         |
| Sesión               | **Capa de Sesión (SessionLayer)**     | Identifica la conversación lógica y al emisor humano.                   | `session_id`, `timestamp_ms`, `sender_user`                                                      |
| Transporte           | **Capa de Transporte (TransportLayer)** | Asegura entrega confiable con stop-and-wait, ACK y retransmisiones.     | `seq_num`, `ack_num`, `flags` (`SYN`, `ACK`, `FIN`, `DATA`, `RETRANSMIT`), `length`              |
| Enlace de datos      | **Capa de Enlace (LinkLayer)**        | Simula direccionamiento físico y detección de errores con CRC.          | `src_mac`, `dst_mac`, `crc`                                                                      |

La capa física real (sockets TCP/UDP) se utiliza fuera del modelo didáctico para transportar los frames resultantes. Esto permite mantener el enfoque conceptual en las capas que el curso necesita estudiar.

## Detalle por capa

### Capa de Aplicación
- Decide *qué* se transmite (texto, imagen, video, binario).
- Proporciona datos para que la GUI reconstruya y muestre el contenido.
- Relevancia académica: muestra cómo se describe semánticamente el mensaje antes de encapsularlo.

### Capa de Sesión
- Cada envío conserva el `session_id` y timestamp, permitiendo enlazar mensajes.
- El campo `sender_user` hace explícito el origen lógico, útil en una demo multiusuario.
- Relevancia académica: conecta el modelo con la administración de sesiones que se ve en la teoría OSI.

### Capa de Transporte
- Implementa **stop-and-wait ARQ**:
  - `seq_num` incremental por emisor.
  - `ack_num` confirma recepción.
  - `flags` controlan handshake (`SYN`), fin de transmisión (`FIN`) y detección de retransmisiones.
- Reenvía el frame completo tras expirar un timeout; los reintentos se registran en la GUI.
- Relevancia académica: permite hablar de fiabilidad, pérdida, latencia y mecanismos de recuperación de errores.

### Capa de Enlace
- Proporciona direcciones MAC simuladas que ayudan a ilustrar el salto físico.
- Calcula un `crc` (CRC32) sobre todo el payload interno. Un error fuerza al receptor a descartar el frame y volver a solicitar la retransmisión.
- Relevancia académica: refuerza la noción de detección de errores antes de entregar el paquete a capas superiores.

## Visualización integrada

Cada encapsulación produce un rastro estructurado:

```
Capa Aplicación -> tamaño payload = N bytes (content_type=text, size=N)
Capa Sesión     -> tamaño payload = ...
Capa Transporte -> tamaño payload = ...
Capa Enlace     -> frame final listo para enviar
```

Durante la recepción se genera la misma traza en sentido inverso, reforzando cómo se quitan los encabezados y se valida la integridad del frame.

## Tipos y condiciones de transmisión

- **Modo UDP:** se puede configurar un porcentaje de pérdida (`udp_loss_rate`); la GUI mostrará retransmisiones marcadas con la bandera `RETRANSMIT`.
- **Modo TCP:** se introduce un retraso artificial (`tcp_delay_range`); se discute la latencia y la necesidad de ACK propios aunque TCP ya sea confiable.

Estos escenarios permiten cumplir plenamente con la instrucción del curso: *“visualizar el proceso de transmisión, tipos de transmisión y condiciones de transmisión (pérdida, retraso, etc.)”.*
