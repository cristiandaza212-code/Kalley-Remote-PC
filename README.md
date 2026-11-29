# Kalley Remote PC

Control remoto para Google TV por IP y código de vinculación, sin ADB. Interfaz RGB para Windows 11.

## Descargar
Abre **Actions > Compilar Kalley Remote PC > última ejecución exitosa > Artifacts > KalleyRemotePC-Windows**. Descarga el ZIP y extrae el único archivo `KalleyRemotePC.exe`. No requiere Python en el equipo de destino.

La primera vinculación requiere que PC y TV estén en la misma red. No se ha verificado todavía con un televisor Kalley real.

## Teclado TV
Abre un campo de texto en Google TV, pulsa **Teclado TV** en el PC, escribe o pega el texto y pulsa Enviar texto. Se usa el método IME nativo de Android TV Remote v2 en lugar de convertir letras en teclas físicas. Admite cadenas con letras, números, espacios y caracteres Unicode si el campo y el TV los aceptan. Los números del teclado directo conservan sus comandos originales. No se garantiza que todos los campos o aplicaciones acepten IME; no se eluden restricciones de entrada del televisor. Las pruebas automatizadas verifican las llamadas locales, no la escritura en un televisor físico.
