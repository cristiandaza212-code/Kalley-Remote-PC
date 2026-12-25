# KalleyRemote para Android

Aplicación Android nativa (Kotlin + Jetpack Compose), separada del cliente de escritorio.

- Paquete: `com.cristiandaza.kalleyremote`
- Android mínimo previsto: 6.0 (API 23)
- Interfaz inicial: IP, panel direccional, OK, Inicio, Atrás, menú y volumen.

## Estado

Esta primera entrega es únicamente la base visual compilable. **La conexión, el emparejamiento Android TV Remote v2 y el envío real de comandos todavía no están implementados.** No instalar como control remoto funcional.

## Compilar

Desde esta carpeta, con Android SDK instalado:

```bash
gradle assembleDebug
```
