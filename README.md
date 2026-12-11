# Kalley Remote PC

Control remoto para Google TV por IP y código de vinculación, sin ADB. Interfaz RGB para Windows 11.

## Descargar
Abre **Actions > Compilar Kalley Remote PC > última ejecución exitosa > Artifacts > KalleyRemotePC-Windows**. Descarga el ZIP y extrae el único archivo `KalleyRemotePC.exe`. No requiere Python en el equipo de destino.

La primera vinculación requiere que PC y TV estén en la misma red. No se ha verificado todavía con un televisor Kalley real.

## Teclado TV
Abre un campo de texto en Google TV, pulsa **Teclado TV** en el PC, escribe o pega el texto y pulsa Enviar texto. Se usa el método IME nativo de Android TV Remote v2 en lugar de convertir letras en teclas físicas. Admite cadenas con letras, números, espacios y caracteres Unicode si el campo y el TV los aceptan. Los números del teclado directo conservan sus comandos originales. No se garantiza que todos los campos o aplicaciones acepten IME; no se eluden restricciones de entrada del televisor. Las pruebas automatizadas verifican las llamadas locales, no la escritura en un televisor físico.

## Comprobación de conexión
Cada diez segundos se revisa el estado de la sesión remota existente (transporte y pérdida de conexión). La biblioteca recibe los pings del TV. No se envían teclas de prueba ni se abre una conexión adicional mientras la sesión está activa. Si se pierde, se intenta reconectar con un límite de ocho segundos por intento. El tiempo de detección de una caída silenciosa depende también del timeout interno del protocolo. No se solicita un código nuevo a menos que el TV requiera volver a vincularse.

## Diseño panorámico
Control circular con flechas y OK, paneles de conexión, dispositivo y volumen, y fondo personalizable recordado localmente. La ventana es redimensionable. No hay barra de escritura; se mantiene el teclado directo. El fondo no se distribuye en el ejecutable; selecciona tu imagen en Cambiar fondo. No se muestra un porcentaje de volumen simulado.

## Acabado visual
Los paneles se dibujan con Pillow usando transparencias, degradados y antialiasing. El fondo permanece local, sin redistribuir la imagen. El control circular detecta cada dirección por geometría; conserva las pulsaciones sostenidas y los atajos originales.

## Ubuntu / Linux (64 bits)

En [GitHub Releases](https://github.com/cristiandaza212-code/Kalley-Remote-PC/releases) descarga `KalleyRemotePC.AppImage` cuando esté disponible. No requiere Wine ni una instalación de Python.

Desde la terminal en la carpeta de descarga:

```bash
chmod +x KalleyRemotePC.AppImage
./KalleyRemotePC.AppImage
```

Si el sistema no puede montar AppImages mediante FUSE, usa:

```bash
./KalleyRemotePC.AppImage --appimage-extract-and-run
```

La versión Linux conserva el diseño y el protocolo de conexión de Windows. La configuración se guarda normalmente en `~/KalleyRemotePC`; puedes volver a vincular tu TV si es necesario. El flujo de compilación comprueba el arranque gráfico en Ubuntu, pero la conexión con un televisor físico y la integración del icono en GNOME requieren pruebas reales. Para añadirlo al menú de aplicaciones, se necesita integración adicional del AppImage.
