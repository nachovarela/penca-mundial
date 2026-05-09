# Migración a WhatsApp Business API

## Pasos para migrar

### 1. Registrar número en Twilio

1. Ir a **Twilio Console** > **Messaging** > **Senders** > **WhatsApp Senders**
2. Registrar tu número de teléfono propio (no el sandbox)
3. Completar el proceso de verificación de Meta Business
4. Esperar aprobación (puede tardar 1-3 días hábiles)

### 2. Crear Content Templates

Los templates son necesarios para enviar mensajes proactivos (fuera de la ventana de 24h).
Ir a: https://console.twilio.com/content-editor

#### Template: Recordatorio pre-partido
```
Nombre: penca_recordatorio
Tipo: Utility
Body:
  ARRANCA EN 1 HORA!
  {{1}} vs {{2}}
  Hora: {{3}} UTC

  {{4}}
Variables:
  1: equipo_local
  2: equipo_visitante
  3: hora
  4: texto_personalizado (predicción o CTA)
```

#### Template: Resultado de partido
```
Nombre: penca_resultado
Tipo: Utility
Body:
  RESULTADO FINAL
  {{1}} {{2}} - {{3}} {{4}}

  {{5}}

  Tu total: {{6}} pts (puesto {{7}})
Variables:
  1: equipo_local
  2: goles_local
  3: goles_visitante
  4: equipo_visitante
  5: texto_prediccion
  6: puntos_totales
  7: posicion
```

#### Template: Resumen diario
```
Nombre: penca_resumen
Tipo: Marketing
Body:
  RESUMEN DEL DIA

  {{1}}

  Ranking:
  {{2}}
Variables:
  1: resultados
  2: tabla
```

#### Template: Partidos del día
```
Nombre: penca_partidos_hoy
Tipo: Marketing
Body:
  PARTIDOS DE HOY

  {{1}}

  {{2}}
Variables:
  1: lista_partidos
  2: texto_personalizado
```

### 3. Configurar variables de entorno

Después de crear los templates, copiar los Content SIDs (HXxxxxxxxxx) a tu `.env`:

```
TWILIO_WHATSAPP_FROM=whatsapp:+TUNUMERO
TWILIO_CONTENT_SID_RECORDATORIO=HXxxxxxxxxx
TWILIO_CONTENT_SID_RESULTADO=HXxxxxxxxxx
TWILIO_CONTENT_SID_RESUMEN=HXxxxxxxxxx
```

### 4. Actualizar webhook URL

En Twilio Console > WhatsApp Senders > tu número:
- Webhook URL: `https://tu-app.railway.app/webhook`
- Method: POST

### 5. Activar templates en el código

En `services/whatsapp.py`, actualizar el dict `TEMPLATES` con los SIDs reales.
Para usar templates en vez de mensajes planos, cambiar las funciones de envío
para llamar a `enviar_template()` cuando el SID esté configurado.

## Ventajas de la migración

- **Mensajes proactivos**: Sin la restricción de ventana de 24h del sandbox
- **Número propio**: Los usuarios ven tu marca, no un número genérico
- **Templates aprobados**: Entrega garantizada, sin filtros de spam
- **Mensajes interactivos nativos**: Botones, listas, y quick replies reales
- **Mayor volumen**: Sin los límites del sandbox (típicamente ~200 msg/día)
- **Verificación**: Badge de verificación en el perfil de WhatsApp

## Costos estimados

- Twilio WhatsApp: ~$0.005/mensaje (utility) o ~$0.015/mensaje (marketing)
- Para 50 usuarios con ~10 msgs/día: ~$75/mes aprox
- El sandbox es gratis pero limitado

## Notas

- Los templates tardan hasta 24h en ser aprobados por Meta
- Los mensajes dentro de la ventana de 24h (respuestas) no necesitan template
- El webhook funciona igual que con el sandbox, no hay cambios en el código
