# Titanio · Control de gastos para macOS

Aplicación de escritorio en Python (PySide6) para controlar y vigilar tus gastos con un solo foco: **tu objetivo principal** (por ejemplo, *Compra de un terreno – $20.000.000*). Lee tus gastos desde los avisos bancarios de Gmail, calcula cada día tu **límite diario y semanal**, muestra tu progreso en gráficos lineales y te alerta, de forma deliberadamente insistente, cuando llegas al **80%** de un límite.

![Panel principal](docs/capturas/panel.png)

> Las capturas usan datos de ejemplo.

## Funciones

| Función | Detalle |
|---|---|
| Objetivo principal | Nombre y monto en CLP (solo dígitos), fecha meta, saldo de partida y sueldo. |
| Ingresos | El sueldo se suma automáticamente el último día hábil de cada mes; los ingresos extra se registran a mano. |
| Gastos desde Gmail | Lectura de solo lectura de los avisos de **Banco de Chile/Edwards** y **BancoEstado/CuentaRUT**. |
| Sincronizado con el widget "Ahorro terreno" | Mismas reglas y parámetros que el widget del iPhone: ambos muestran los mismos números. |
| Siempre al día | Un servicio de macOS (`launchd`) revisa Gmail cada 5 minutos, aunque la app esté cerrada. |
| Gráficos lineales | Ahorro acumulado real vs. trayectoria ideal, y gasto diario vs. límite diario. |
| Alertas al 80% y 100% | Notificación, alarma en bucle, el ícono rebota en el Dock, aviso a pantalla completa que solo se cierra escribiendo **ENTIENDO** y aviso por voz al 100%. |

## Requisitos

- macOS 12 o superior.
- Python 3.11 o superior (`python3 --version`). Si no lo tienes: `brew install python@3.12` o el instalador de [python.org](https://www.python.org/downloads/macos/).
- Una cuenta de Google (Gmail) donde recibes los avisos del banco.

## Instalación rápida

```bash
git clone https://github.com/RodrigoAvila321/Aplicaci-n-de-gastos.git
cd Aplicaci-n-de-gastos
./scripts/run.sh
```

`run.sh` crea un entorno virtual (`.venv`), instala las dependencias la primera vez y abre la app.

Para tenerla como aplicación con ícono en el Dock:

```bash
./scripts/build_app.sh     # genera dist/Titanio.app
```

Mueve `dist/Titanio.app` a **Aplicaciones**. La primera vez ábrela con **clic derecho › Abrir** (no está firmada por Apple).

## Primer inicio

1. La app te pide la **fecha meta** (mes y año). Es necesaria para calcular cuánto ahorrar cada mes y tus límites.
2. Revisa en **Objetivo** los valores tomados del widget "Ahorro terreno": meta $20.000.000, saldo de partida $1.406.085 al 17-12-2026 y sueldo $1.820.000. Puedes cambiarlos.
3. Conecta Gmail (sección siguiente).
4. En **Ajustes**, activa la **sincronización en segundo plano**.
5. Prueba las alertas con **Ajustes › Probar alerta 80% / 100%**.

## Conectar Gmail (una sola vez, ~10 minutos)

La app usa la API oficial de Gmail con permiso de **solo lectura** (`gmail.readonly`). Necesitas crear un "cliente OAuth" propio y gratuito en Google Cloud:

1. Entra a <https://console.cloud.google.com/> con tu cuenta de Gmail y crea un proyecto (por ejemplo, `Titanio`).
2. **APIs y servicios › Biblioteca** → busca **Gmail API** → **Habilitar**.
3. **APIs y servicios › Pantalla de consentimiento de OAuth** (o *Google Auth Platform › Branding*):
   - Tipo de usuario: **Externo**. Nombre de la app: `Titanio`. Correo de asistencia: el tuyo.
   - En **Público / Usuarios de prueba**, agrega tu propio correo.
4. **Credenciales › Crear credenciales › ID de cliente de OAuth** → tipo **App de escritorio** → **Crear** → **Descargar JSON**.
5. En Titanio: **Ajustes › 1. Elegir credentials.json…** y selecciona el archivo descargado.
6. **2. Conectar Gmail**: se abre el navegador; elige tu cuenta y autoriza. Google mostrará "Google no verificó esta app": es tu propio proyecto, así que entra a **Configuración avanzada › Ir a Titanio**.

> **Evita reconectar cada semana:** mientras el proyecto esté en modo *Prueba*, Google vence el permiso a los 7 días. En **Pantalla de consentimiento › Estado de publicación**, presiona **Publicar app** (pasa a *En producción*). Para uso personal no necesitas verificación: solo verás el aviso del paso 6. Si el permiso vence, Titanio te avisa con una notificación para que vuelvas a conectar.

El archivo `credentials.json` y el token quedan en `~/Library/Application Support/Titanio/`, con permisos solo para tu usuario.

## Cómo se lee Gmail (las mismas reglas del widget "Ahorro terreno")

- Búsqueda: `{from:bancochile.cl from:bancoestado.cl} -from:mensajeria@correobancoestado.cl -category:promotions`, desde la fecha de inicio (17-12-2026).
- **Cuentan:** compras, cargos, giros, avances, pagos y transferencias a terceros.
- **No cuentan:** publicidad, abonos, depósitos, reembolsos, devoluciones, reversas, anulaciones, rechazos y transferencias a tus propias cuentas.
- El monto y el comercio salen del resumen del correo; en transferencias y comprobantes de pago se lee el cuerpo.
- Si un aviso se leyó mal, en **Gastos** puedes **descartarlo** (deja de contar) o agregar un gasto manual.

## Cálculos

**Ahorro** (igual que el widget):

```
ahorro actual          = saldo de partida + sueldos recibidos − total gastado (+ ingresos extra, solo en el Mac)
gasto mensual estimado = total gastado ÷ días desde el inicio × 30
meses para la meta     = (meta − ahorro actual) ÷ (sueldo − gasto mensual estimado), hacia arriba
```

**Límites** (con monto + fecha meta):

```
ahorro requerido del mes = lo que falta al iniciar el mes ÷ meses que quedan hasta la fecha meta
presupuesto del mes      = ingresos del mes − ahorro requerido
límite diario            = (presupuesto − gastado en el mes antes de hoy) ÷ días que quedan del mes
límite semanal           = gastado en la semana antes de hoy + límite diario × días que quedan de la semana (lun–dom)
```

- El límite diario se recalcula cada día: si gastas menos, tienes más margen después; si te excedes, el exceso se reparte entre los días que quedan.
- En el primer mes (desde la fecha de inicio) el sueldo y el ahorro requerido se prorratean.
- **Diferencia con el iPhone:** los ingresos extra registrados en el Mac suman a tu ahorro, pero el widget no los conoce. El panel muestra esa diferencia aparte.

## Alertas

| Nivel | Qué pasa |
|---|---|
| **80%** del límite diario o semanal | Notificación de macOS, alarma en bucle, el ícono rebota en el Dock y aparece un aviso a pantalla completa, siempre encima, que vuelve al frente y **solo se cierra escribiendo ENTIENDO**. Si sigues sobre el umbral, vuelve cada **30 minutos**. |
| **100%** o más | Todo lo anterior, en rojo, y un **aviso por voz** que se repite: *"Límite diario superado. Estás alejándote de: Compra de un terreno"*. |

Con el servicio activo, las alertas llegan aunque la app esté cerrada: el servicio la abre directamente en modo alerta. El umbral (50–95%) y la voz se ajustan en **Objetivo**.

> Si no ves las notificaciones, revisa **Configuración del Sistema › Notificaciones** y permite las de *Editor de Scripts* (las notificaciones se envían con `osascript`).

![Alerta al 80%](docs/capturas/alerta80.png)

## Segundo plano y datos

- Servicio: `~/Library/LaunchAgents/cl.titanio.sync.plist`. Ejecuta `titanio --sync` cada 5 minutos (y al iniciar sesión). Se activa y desactiva desde **Ajustes**.
- Registro: `~/Library/Application Support/Titanio/logs/sync.log`.
- Base de datos: `~/Library/Application Support/Titanio/titanio.sqlite3` (SQLite local, compartida por la app y el servicio).
- Nada sale de tu Mac salvo la consulta de solo lectura a Gmail.

Uso por línea de comandos:

```bash
.venv/bin/python -m titanio            # abre la app
.venv/bin/python -m titanio --sync     # sincroniza y revisa alertas una vez
.venv/bin/python -m titanio --alert    # abre la app mostrando la alerta vigente
```

## Desarrollo

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

```
titanio/
  budget.py         cálculo de ahorro, límites y series de los gráficos
  calendar_cl.py    feriados y día de pago (último día hábil)
  gmail_parser.py   reglas de lectura de avisos (idénticas al widget)
  gmail_client.py   OAuth y API de Gmail (solo lectura)
  sync.py           sincronización incremental sin duplicados
  alerts.py         reglas 80%/100%, reaviso cada 30 min, notificaciones y voz
  agent.py          servicio launchd
  service.py        sincronización en segundo plano y alertas
  db.py             base SQLite
  ui/               interfaz PySide6 (tema metálico, panel, gráficos, alerta a pantalla completa)
tests/              pruebas del núcleo y prueba de humo de la interfaz
```
