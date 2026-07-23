# Handoff — Sub-proyecto: alertas USD/CLP por email con momentum

**Estado:** propuesta / no iniciado
**Fecha:** 2026-07-22
**Rama sugerida para arrancar:** nueva, a partir de `feature/zscore-analysis`
**Autor del handoff:** sesión previa (Claude) + Mauricio

---

## 1. Idea en una línea

En vez de mostrar la cotización en el panel LED, **enviar un email periódico** con el
estado del USD/CLP: precio, si está barato/caro (z-score) y — lo nuevo — un
**indicador de momentum** que estime la *fuerza* con la que el precio viene
subiendo o bajando.

## 2. Motivación

- El display LED es "glanceable" pero pasivo: hay que mirarlo. Un **email** llega
  solo y sirve como alerta/registro (ej. resumen diario, o disparo cuando algo
  cruza un umbral).
- Es una salida distinta para **el mismo backend de datos e indicadores** que ya
  existe. El display y el email son solo dos "renderers" del mismo dato.
- Suma la pregunta abierta de la conversación: **¿con qué impulso seguirá
  moviéndose el precio?** → indicadores de momentum (MACD, ADX, etc.).

## 3. Qué ya existe y se reutiliza

Todo esto está en la rama `feature/zscore-analysis` (o su base):

| Pieza | Archivo | Rol en el sub-proyecto |
|---|---|---|
| Fetch de precio actual | `rate_source.py` → `get_usd_clp()` | Fuente del precio + variación del día |
| z-score barato/caro | `indicators.py` → `zscore()`, `category()` | Contexto de nivel (ya hecho) |
| Cierres diarios cacheados | `rate_source.py` → `_get_daily_closes()` | Serie histórica para calcular indicadores |
| Análisis / gráficos | `analysis/zscore_analysis.py` | Base para generar el gráfico que se adjunta al mail |

**Principio de diseño a mantener:** la lógica de datos/indicadores es agnóstica a
la salida. El email es un consumidor más, igual que el `renderer.py` del panel.
No meter lógica de negocio dentro del envío de mail.

## 4. Alcance propuesto (MVP del sub-proyecto)

Un script que, al ejecutarse:

1. Trae el precio actual + cierres diarios (ya resuelto).
2. Calcula:
   - **z-score** (barato/caro) — ya existe.
   - **momentum** (nuevo, ver §5).
3. Arma un email con un resumen legible + (opcional) un gráfico adjunto.
4. Lo envía por SMTP.
5. Se dispara por un scheduler externo (cron / Task Scheduler de Windows) — ej.
   una vez al día tras el cierre, o cada hora.

Dos modos posibles (elegir, ver §8):
- **Resumen periódico:** siempre manda (ej. mail diario con el estado).
- **Alerta por umbral:** solo manda cuando pasa algo (z extremo, cruce de MACD,
  cambio de régimen de momentum).

## 5. Indicador de momentum a incorporar

Recomendación de la conversación (de mayor a menor prioridad):

### Primario: **MACD**
```
MACD       = EMA(12) − EMA(26)     # dirección + intensidad del impulso
señal      = EMA(9) del MACD
histograma = MACD − señal          # ¿el impulso acelera o se agota?
```
Lectura para el mail:
- Histograma **positivo y creciendo** → impulso alcista acelerando.
- Positivo y **encogiéndose** → sube pero perdiendo fuerza (posible techo).
- (espejo para el lado bajista).

### Secundario: **ADX (+DI / −DI)**
Mide la *fuerza* de la tendencia (0–100), no el nivel. ADX > 25 = tendencia con
convicción. Buen filtro: "hay impulso, ¿pero tiene convicción?".

### Alternativas simples: **ROC / Momentum** (% de cambio en N días) o **RSI**.

Implementar en un módulo nuevo `indicators.py` (ampliar) o `momentum.py`,
**funciones puras** (entran precios, sale el valor), como ya se hizo con el
z-score, para que sean testeables y reutilizables por display y email.

## 6. ⚠️ Validar ANTES de construir (paso recomendado)

Antes de poner el momentum en producción, **backtestearlo** igual que hicimos con
el z-score en `analysis/zscore_analysis.py`:

- ¿El MACD/momentum realmente *precede* al movimiento en USD/CLP, o da whipsaw?
- Recordar el hallazgo previo: el **z-score NO predijo retornos** en este par
  (corr ≈ −0.06 a 20 días). El momentum es otra familia y en FX suele tener algo
  más de persistencia, **pero no asumirlo** — medirlo.
- Entregable: una figura + stats de "retorno futuro según señal de momentum".

Esto define si el email vende una señal útil o solo ruido bonito.

## 7. Arquitectura tentativa

```
rate_source.py     (existe)  precio actual + cierres diarios
indicators.py      (existe)  z-score  [+ agregar momentum, o momentum.py]
report.py          (nuevo)   arma el texto/HTML del email a partir de un snapshot
                             + indicadores  (análogo a layout.py del panel)
emailer.py         (nuevo)   envía por SMTP; credenciales por env/.env
send_alert.py      (nuevo)   entry point: junta todo y dispara (lo llama el cron)
analysis/…         (existe)  backtest del momentum (paso §6)
```

Flujo: `send_alert.py` → fetch (rate_source) → indicadores → `report.py` (contenido)
→ `emailer.py` (envío). Scheduler externo llama a `send_alert.py`.

## 8. Decisiones abiertas (para Mauricio)

1. **Frecuencia / modo:** ¿mail diario de resumen, o solo alertas por umbral? (o ambos).
2. **Proveedor de envío:**
   - **SMTP Gmail** con *App Password* (simple, el mail del usuario es Gmail), o
   - **API tipo SendGrid/Mailgun** (más robusto, requiere cuenta/API key).
3. **Contenido del mail:** ¿solo texto?, ¿HTML lindo?, ¿adjuntar el gráfico
   (`analysis/…` genera PNG)?
4. **Destinatario(s):** ¿solo a vos?, ¿lista?
5. **Umbrales de alerta** (si va por umbral): ¿z ≤ −2?, ¿cruce de señal del MACD?,
   ¿cambio de signo del histograma?
6. **Dónde corre el scheduler:** ¿la misma PC (Task Scheduler), un servidor, la Pi?

## 9. Manejo de secretos (importante)

- Credenciales SMTP / API key **nunca en el repo**. Usar variables de entorno o un
  archivo `.env` **gitigneado** (ya hay `.env` en `.gitignore`).
- Recordatorio: este repo ya tuvo que limpiar datos personales del historial.
  Extremar cuidado de no commitear el App Password ni el/los email destino si son
  sensibles.

## 10. Próximos pasos sugeridos (orden)

1. Crear rama `feature/email-alerts` desde `feature/zscore-analysis`.
2. Implementar `momentum.py` (MACD como mínimo) con tests unitarios.
3. **Backtest de momentum** en `analysis/` (§6) → decidir si sigue.
4. Definir §8 (frecuencia, proveedor, contenido) con Mauricio.
5. `report.py` + `emailer.py` + `send_alert.py`; probar envío a sí mismo.
6. Documentar el setup del scheduler y las env vars en un README.

## 11. Caveats

- Ningún indicador (z-score ni momentum) garantiza el rumbo. Son **contexto**.
- El momentum funciona en tendencia y falla en rango (whipsaw).
- Esto es una herramienta informativa/personal, **no asesoramiento financiero**.
