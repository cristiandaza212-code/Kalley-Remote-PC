package com.cristiandaza.kalleyremote

import android.os.Bundle
import android.Manifest
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cristiandaza.kalleyremote.protocol.AndroidTvRemoteV2Client
import com.cristiandaza.kalleyremote.protocol.ConnectionStatus
import com.cristiandaza.kalleyremote.protocol.RemoteKey
import kotlinx.coroutines.launch

private val Ink = Color(0xFF11121A)
private val Panel = Color(0xFF202231)
private val Pink = Color(0xFFE7A6D0)
private val Lavender = Color(0xFFB9A6F4)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KalleyRemoteApp() }
    }
}

@Composable
private fun KalleyRemoteApp() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val client = remember { AndroidTvRemoteV2Client(context.applicationContext, scope) }
    val status by client.status.collectAsState()
    var ip by remember { mutableStateOf("") }
    var pin by remember { mutableStateOf("") }
    var showPair by remember { mutableStateOf(false) }
    var micActive by remember { mutableStateOf(false) }
    var micJob by remember { mutableStateOf<Job?>(null) }
    var micRecorder by remember { mutableStateOf<AudioRecord?>(null) }
    val micPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) scope.launch { beginVoiceCapture(client, { micActive = it }, { micJob = it }, { micRecorder = it }) }
    }

    LaunchedEffect(status) {
        if (status is ConnectionStatus.NeedsPairing) {
            pin = ""
            showPair = true
        } else if (status is ConnectionStatus.Connected) {
            showPair = false
        }
    }

    MaterialTheme(colorScheme = darkColorScheme(
        primary = Pink, secondary = Lavender, background = Ink, surface = Panel
    )) {
        Surface(Modifier.fillMaxSize(), color = Ink) {
            Column(
                Modifier.fillMaxSize().padding(horizontal = 20.dp, vertical = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.Tv, null, tint = Pink, modifier = Modifier.size(30.dp))
                    Spacer(Modifier.width(10.dp))
                    Text("KalleyRemote", fontSize = 25.sp, fontWeight = FontWeight.Bold, color = Color.White)
                }
                Text("Control para Google TV", color = Lavender, fontSize = 13.sp)
                Spacer(Modifier.height(18.dp))

                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = Panel),
                    shape = RoundedCornerShape(22.dp)
                ) {
                    Column(Modifier.fillMaxWidth().padding(15.dp)) {
                        Text("Conectar a tu TV", color = Color.White, fontWeight = FontWeight.SemiBold)
                        Spacer(Modifier.height(8.dp))
                        OutlinedTextField(
                            value = ip,
                            onValueChange = { ip = it.trim() },
                            label = { Text("Dirección IP de la TV") },
                            placeholder = { Text("192.168.1.100") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal)
                        )
                        Spacer(Modifier.height(8.dp))
                        Button(
                            onClick = {
                                if (ip.isNotBlank()) scope.launch { client.connect(ip.trim()) }
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Icon(Icons.Default.Wifi, null)
                            Spacer(Modifier.width(8.dp))
                            Text("Conectar")
                        }
                        Text(statusText(status), color = statusColor(status), fontSize = 12.sp)
                    }
                }

                Spacer(Modifier.height(18.dp))
                Text("CONTROL", color = Lavender, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(10.dp))
                Dpad(
                    onUp = { client.sendKey(RemoteKey.DPAD_UP) },
                    onDown = { client.sendKey(RemoteKey.DPAD_DOWN) },
                    onLeft = { client.sendKey(RemoteKey.DPAD_LEFT) },
                    onRight = { client.sendKey(RemoteKey.DPAD_RIGHT) },
                    onOk = { client.sendKey(RemoteKey.DPAD_CENTER) }
                )
                Spacer(Modifier.height(14.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ActionButton("Atrás", Icons.Default.ArrowBack) { client.sendKey(RemoteKey.BACK) }
                    ActionButton("Inicio", Icons.Default.Home) { client.sendKey(RemoteKey.HOME) }
                    ActionButton("Menú", Icons.Default.Settings) { client.sendKey(RemoteKey.MENU) }
                }
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ActionButton("Vol −", Icons.Default.VolumeDown) { client.sendKey(RemoteKey.VOLUME_DOWN) }
                    ActionButton("Silencio", Icons.Default.VolumeOff) { client.sendKey(RemoteKey.VOLUME_MUTE) }
                    ActionButton("Vol +", Icons.Default.VolumeUp) { client.sendKey(RemoteKey.VOLUME_UP) }
                }
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ActionButton("Play/Pausa", Icons.Default.PlayArrow) { client.sendKey(RemoteKey.MEDIA_PLAY_PAUSE) }
                    ActionButton("Entrada TV", Icons.Default.Input) { client.sendKey(RemoteKey.TV_INPUT) }
                }
                Spacer(Modifier.height(10.dp))
                Button(
                    onClick = {
                        if (micActive) {
                            micJob?.cancel()
                            micRecorder?.let { try { if (it.recordingState == AudioRecord.RECORDSTATE_RECORDING) it.stop() } catch (_: Exception) {} }
                            micRecorder?.release()
                            micRecorder = null
                            micJob = null
                            client.endVoice()
                            micActive = false
                        } else if (status is ConnectionStatus.Connected) {
                            if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                                scope.launch { beginVoiceCapture(client, { micActive = it }, { micJob = it }, { micRecorder = it }) }
                            } else micPermission.launch(Manifest.permission.RECORD_AUDIO)
                        }
                    },
                    enabled = status is ConnectionStatus.Connected,
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = if (micActive) Color(0xFF9D536F) else Lavender, contentColor = Ink)
                ) {
                    Icon(if (micActive) Icons.Default.MicOff else Icons.Default.Mic, null)
                    Spacer(Modifier.width(8.dp))
                    Text(if (micActive) "Detener micrófono" else "Hablar con Google Assistant")
                }
                Spacer(Modifier.weight(1f))
                Text("Teléfono y TV deben estar en la misma red Wi-Fi", color = Color.Gray, fontSize = 11.sp)
                Text("El micrófono se activa solo al tocar el botón.", color = Color.Gray, fontSize = 10.sp)
            }
        }
    }

    if (showPair) {
        AlertDialog(
            onDismissRequest = { },
            title = { Text("Emparejar con la TV") },
            text = {
                Column {
                    Text("La TV debe mostrar un código de 6 caracteres. Escríbelo aquí para autorizar KalleyRemote.")
                    Spacer(Modifier.height(12.dp))
                    OutlinedTextField(
                        value = pin,
                        onValueChange = { value -> pin = value.uppercase().filter { it.isLetterOrDigit() }.take(6) },
                        label = { Text("Código de la TV") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Ascii)
                    )
                }
            },
            confirmButton = {
                Button(
                    enabled = pin.length == 6,
                    onClick = { scope.launch { client.finishPairing(pin) } }
                ) { Text("Emparejar") }
            },
            dismissButton = {
                TextButton(onClick = { showPair = false; client.disconnect() }) { Text("Cancelar") }
            }
        )
    }
}

private fun statusText(status: ConnectionStatus): String = when (status) {
    ConnectionStatus.Disconnected -> "Sin conectar"
    is ConnectionStatus.Connecting -> status.message
    is ConnectionStatus.NeedsPairing -> "Escribe el código que aparece en tu TV"
    is ConnectionStatus.Connected -> "Conectado a la TV · ${status.host}"
    is ConnectionStatus.Error -> status.message
}

private fun statusColor(status: ConnectionStatus): Color =
    if (status is ConnectionStatus.Error) Color(0xFFFF9B9B) else Lavender

@Composable
private fun Dpad(
    onUp: () -> Unit, onDown: () -> Unit, onLeft: () -> Unit,
    onRight: () -> Unit, onOk: () -> Unit
) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        DpadButton(Icons.Default.KeyboardArrowUp, onUp)
        Row(verticalAlignment = Alignment.CenterVertically) {
            DpadButton(Icons.Default.KeyboardArrowLeft, onLeft)
            Button(
                onClick = onOk,
                modifier = Modifier.size(82.dp),
                shape = CircleShape,
                colors = ButtonDefaults.buttonColors(containerColor = Pink, contentColor = Ink)
            ) { Text("OK", fontWeight = FontWeight.Bold, fontSize = 18.sp) }
            DpadButton(Icons.Default.KeyboardArrowRight, onRight)
        }
        DpadButton(Icons.Default.KeyboardArrowDown, onDown)
    }
}

@Composable
private fun DpadButton(icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit) {
    FilledIconButton(
        onClick = onClick,
        modifier = Modifier.size(58.dp),
        colors = IconButtonDefaults.filledIconButtonColors(containerColor = Panel, contentColor = Lavender)
    ) { Icon(icon, null, modifier = Modifier.size(32.dp)) }
}

@Composable
private fun ActionButton(
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit
) {
    FilledTonalButton(onClick = onClick, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 9.dp)) {
        Icon(icon, null, modifier = Modifier.size(16.dp))
        Spacer(Modifier.width(4.dp))
        Text(label, fontSize = 11.sp)
    }
}


private suspend fun beginVoiceCapture(
    client: AndroidTvRemoteV2Client,
    setActive: (Boolean) -> Unit,
    setJob: (Job?) -> Unit,
    setRecorder: (AudioRecord?) -> Unit
) {
    if (client.status.value !is ConnectionStatus.Connected) return
    val session = client.startVoice() ?: return
    val minBuffer = AudioRecord.getMinBufferSize(
        8000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
    )
    if (minBuffer <= 0) {
        client.endVoice()
        return
    }
    val recorder = AudioRecord(
        MediaRecorder.AudioSource.VOICE_RECOGNITION,
        8000,
        AudioFormat.CHANNEL_IN_MONO,
        AudioFormat.ENCODING_PCM_16BIT,
        maxOf(minBuffer, 40 * 1024)
    )
    if (recorder.state != AudioRecord.STATE_INITIALIZED) {
        recorder.release()
        client.endVoice()
        return
    }
    try {
        recorder.startRecording()
        setRecorder(recorder)
        setActive(true)
        val job = kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.currentCoroutineContext()).launch(Dispatchers.IO) {
            val chunk = ByteArray(20 * 1024)
            try {
                while (isActive && client.status.value is ConnectionStatus.Connected) {
                    val count = recorder.read(chunk, 0, chunk.size, AudioRecord.READ_BLOCKING)
                    if (count > 0) client.sendVoice(chunk, count)
                    else if (count < 0) break
                }
            } finally {
                try { if (recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) recorder.stop() } catch (_: Exception) {}
                recorder.release()
                client.endVoice()
            }
        }
        setJob(job)
        job.invokeOnCompletion {
            setActive(false)
            setRecorder(null)
            setJob(null)
        }
    } catch (_: Exception) {
        try { recorder.release() } catch (_: Exception) {}
        client.endVoice()
        setActive(false)
    }
}
